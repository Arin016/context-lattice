from __future__ import annotations

import hashlib
import json
import os
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from .store import Event, MemoryStore, utc_now

ADAPTER_VERSIONS = {
    "canonical": "1", "codex": "1", "cursor": "1", "kiro": "1", "claude": "1", "generic": "1",
}


@dataclass(frozen=True)
class NormalizedMessage:
    conversation_id: str
    occurred_at: str
    actor: str
    content: str
    fact_key: str | None
    entities: tuple[str, ...]
    locator: str
    raw_json: str


@dataclass
class ImportResult:
    adapter: str
    imported: int = 0
    skipped: int = 0
    duplicates: int = 0
    conversations: set[str] = field(default_factory=set)
    errors: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ImportLimits:
    max_files: int = 100_000
    max_file_bytes: int = 128 * 1024 * 1024
    max_record_bytes: int = 8 * 1024 * 1024
    max_content_chars: int = 2_000_000

    @classmethod
    def from_environment(cls) -> "ImportLimits":
        return cls(
            max_files=positive_env("CONTEXT_LATTICE_MAX_FILES", cls.max_files),
            max_file_bytes=positive_env("CONTEXT_LATTICE_MAX_FILE_BYTES", cls.max_file_bytes),
            max_record_bytes=positive_env("CONTEXT_LATTICE_MAX_RECORD_BYTES", cls.max_record_bytes),
            max_content_chars=positive_env("CONTEXT_LATTICE_MAX_CONTENT_CHARS", cls.max_content_chars),
        )


def import_path(
    store: MemoryStore,
    source: str | Path,
    adapter: str = "auto",
    *,
    limits: ImportLimits | None = None,
    allowed_roots: tuple[Path, ...] | None = None,
) -> ImportResult:
    limits = limits or ImportLimits.from_environment()
    path = Path(source).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(path)
    if allowed_roots and not within_roots(path, allowed_roots):
        raise PermissionError(f"source is outside allowed roots: {path}")
    files = []
    for candidate in path.rglob("*") if path.is_dir() else [path]:
        if not candidate.is_file() or candidate.suffix.lower() not in {".json", ".jsonl"}:
            continue
        resolved = candidate.resolve()
        if allowed_roots and not within_roots(resolved, allowed_roots):
            raise PermissionError(f"source symlink escapes allowed roots: {candidate}")
        files.append(resolved)
        if len(files) > limits.max_files:
            raise ValueError(f"source contains more than {limits.max_files} JSON files")
    files.sort()
    aggregate = ImportResult(adapter=adapter)
    observed_adapters: set[str] = set()
    for file in files:
        if file.stat().st_size > limits.max_file_bytes:
            aggregate.skipped += 1
            aggregate.errors.append(f"{file}: file exceeds {limits.max_file_bytes} bytes")
            continue
        try:
            result = import_file(store, file, adapter, limits=limits)
        except Exception as exc:
            store.db.rollback()
            aggregate.errors.append(f"{file}: {type(exc).__name__}: {exc}")
            continue
        if result.imported or result.duplicates:
            observed_adapters.add(result.adapter)
        aggregate.imported += result.imported
        aggregate.skipped += result.skipped
        aggregate.duplicates += result.duplicates
        aggregate.conversations |= result.conversations
        aggregate.errors.extend(f"{file}: {error}" for error in result.errors)
    if adapter == "auto" and observed_adapters:
        aggregate.adapter = next(iter(observed_adapters)) if len(observed_adapters) == 1 else "mixed"
    return aggregate


def import_file(
    store: MemoryStore, path: Path, requested_adapter: str = "auto", *, limits: ImportLimits | None = None
) -> ImportResult:
    limits = limits or ImportLimits.from_environment()
    if path.stat().st_size > limits.max_file_bytes:
        raise ValueError(f"file exceeds {limits.max_file_bytes} bytes")
    records = list(read_records(path))
    adapter = detect_adapter([record for _, record, _ in records]) if requested_adapter == "auto" else requested_adapter
    if requested_adapter == "auto" and adapter == "generic":
        path_text = str(path).lower()
        if "/.cursor/" in path_text or "/agent-transcripts/" in path_text:
            adapter = "cursor"
        elif "/.claude/" in path_text:
            adapter = "claude"
    if adapter not in {"canonical", "codex", "cursor", "kiro", "claude", "generic"}:
        raise ValueError(f"unsupported adapter: {adapter}")
    hints = conversation_hints(records, path)
    sibling = path.with_suffix(".json")
    if path.suffix.lower() == ".jsonl" and sibling.exists():
        try:
            metadata = json.loads(sibling.read_text(encoding="utf-8"))
            hints["id"] = str(first(metadata, "session_id", "sessionId", "id") or hints["id"])
            hints["created_at"] = str(first(metadata, "created_at", "createdAt") or hints.get("created_at", ""))
        except (OSError, json.JSONDecodeError):
            pass
    store.db.execute("BEGIN IMMEDIATE")
    result = ImportResult(adapter=adapter)
    for locator, record, raw_json in records:
        if isinstance(record, dict) and "_parse_error" in record:
            result.skipped += 1
            result.errors.append(f"{locator}: invalid JSON")
            continue
        if len(raw_json.encode("utf-8")) > limits.max_record_bytes:
            result.skipped += 1
            result.errors.append(f"{locator}: record exceeds {limits.max_record_bytes} bytes")
            continue
        messages = normalize_record(record, locator, raw_json, adapter, hints)
        if not messages:
            result.skipped += 1
            continue
        for message in messages:
            if len(message.content) > limits.max_content_chars:
                result.skipped += 1
                result.errors.append(f"{message.locator}: content exceeds {limits.max_content_chars} characters")
                continue
            digest = hashlib.sha256(message.raw_json.encode()).hexdigest()
            existed = store.db.execute(
                "SELECT 1 FROM events WHERE source_uri=? AND source_record=? AND source_hash=?",
                (str(path), message.locator, digest),
            ).fetchone()
            try:
                store.append(
                    message.conversation_id, message.occurred_at, message.actor, message.content,
                    fact_key=message.fact_key, entities=message.entities,
                    metadata={"adapter": adapter}, source_type=adapter, source_uri=str(path),
                    source_record=message.locator, source_hash=digest,
                    raw_record_json=message.raw_json,
                    commit=False,
                )
                result.conversations.add(message.conversation_id)
                if existed:
                    result.duplicates += 1
                else:
                    result.imported += 1
            except Exception as exc:
                result.errors.append(f"{message.locator}: {exc}")
    store.db.execute(
        """INSERT INTO import_runs
           (source_uri,adapter,imported,skipped,errors_json,adapter_version,created_at)
           VALUES(?,?,?,?,?,?,?)""",
        (
            str(path), adapter, result.imported, result.skipped, json.dumps(result.errors),
            ADAPTER_VERSIONS[adapter], utc_now(),
        ),
    )
    store.db.commit()
    return result


def read_records(path: Path) -> Iterator[tuple[str, Any, str]]:
    if path.suffix.lower() == ".jsonl":
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    value = json.loads(line)
                except json.JSONDecodeError as exc:
                    yield f"line:{line_number}", {"_parse_error": str(exc)}, canonical_json({"raw": line.rstrip("\n")})
                    continue
                yield f"line:{line_number}", value, canonical_json(value)
        return
    value = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(value, list):
        for index, record in enumerate(value):
            yield f"/{index}", record, canonical_json(record)
    else:
        yield "/", value, canonical_json(value)


def detect_adapter(records: list[Any]) -> str:
    dicts = [record for record in records if isinstance(record, dict)]
    if any(record.get("type") in {"session_meta", "response_item", "event_msg", "turn_context"} for record in dicts):
        return "codex"
    if any(record.get("kind") in {"Prompt", "AssistantMessage", "ToolResults", "Compaction", "Clear"} for record in dicts):
        return "kiro"
    if any(isinstance(record.get("payload"), dict) and record["payload"].get("type") in {"session_metadata", "user", "assistant", "tool_call", "tool_result"} for record in dicts):
        return "kiro"
    if any(record.get("_type") == "metadata" for record in dicts):
        return "kiro"
    if any(record.get("type") in {"user", "assistant"} and isinstance(record.get("message"), dict) for record in dicts):
        return "claude"
    if any(any(key in record for key in ("composerId", "bubbleId", "cursorVersion")) for record in dicts):
        return "cursor"
    if any(record.get("schema") == "context-lattice/v1" for record in dicts):
        return "canonical"
    return "generic"


def conversation_hints(records: list[tuple[str, Any, str]], path: Path) -> dict[str, str]:
    hints = {"id": path.stem, "title": path.stem}
    for _, record, _ in records:
        if not isinstance(record, dict):
            continue
        payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
        is_metadata = (
            record.get("type") == "session_meta"
            or record.get("_type") == "metadata"
            or payload.get("type") == "session_metadata"
            or any(key in record for key in ("conversation_id", "conversationId", "thread_id", "threadId", "session_id", "sessionId"))
        )
        if not is_metadata:
            continue
        for key in ("conversation_id", "conversationId", "thread_id", "threadId", "session_id", "sessionId", "id"):
            value = record.get(key) or payload.get(key)
            if isinstance(value, (str, int)):
                hints["id"] = str(value)
                break
        for key in ("title", "thread_name", "name"):
            if isinstance(record.get(key), str):
                hints["title"] = record[key]
                break
        created = first(record, "created_at", "createdAt", "timestamp") or first(payload, "created_at", "createdAt", "timestamp")
        if created:
            hints["created_at"] = str(created)
    return hints


def normalize_record(
    record: Any, locator: str, raw_json: str, adapter: str, hints: dict[str, str]
) -> list[NormalizedMessage]:
    if not isinstance(record, dict) or "_parse_error" in record:
        return []
    conversation_id = str(
        first(record, "conversation_id", "conversationId", "thread_id", "threadId", "session_id", "sessionId")
        or hints["id"]
    )
    containers = []
    for key in ("messages", "events", "turns", "conversation", "chat", "bubbles"):
        if isinstance(record.get(key), list):
            containers.append((key, record[key]))
    if containers:
        output = []
        for key, values in containers:
            for index, child in enumerate(values):
                child_raw = canonical_json(child)
                output.extend(normalize_record(child, f"{locator.rstrip('/')}/{key}/{index}", child_raw, adapter, {**hints, "id": conversation_id}))
        return output

    payload = record.get("payload") if isinstance(record.get("payload"), dict) else record
    if adapter == "codex" and record.get("type") == "response_item":
        payload = record.get("payload", {})
    if adapter == "kiro" and record.get("kind"):
        kind = record.get("kind")
        payload = record.get("data") if isinstance(record.get("data"), dict) else {}
        role = {"Prompt": "user", "AssistantMessage": "assistant", "ToolResults": "tool", "Compaction": "system"}.get(kind)
        content = extract_content(payload) or (flatten_content(payload.get("summary")) if kind == "Compaction" else "")
    else:
        role = extract_role(payload) or extract_role(record)
        content = extract_content(payload) or extract_content(record)
    if not role or not content:
        return []
    timestamp = str(
        first(record, "timestamp", "ts", "created_at", "createdAt", "date")
        or first(payload, "timestamp", "ts", "created_at", "createdAt", "date")
        or hints.get("created_at")
        or "1970-01-01T00:00:00Z"
    )
    fact_key = first(payload, "fact_key", "factKey")
    entities_value = payload.get("entities", [])
    entities = tuple(str(item) for item in entities_value) if isinstance(entities_value, list) else ()
    return [NormalizedMessage(
        conversation_id=conversation_id, occurred_at=timestamp, actor=role,
        content=content.strip(), fact_key=str(fact_key) if fact_key else None,
        entities=entities, locator=locator, raw_json=raw_json,
    )]


def extract_role(value: dict[str, Any]) -> str | None:
    role = first(value, "role", "speaker", "author", "sender")
    if isinstance(role, dict):
        role = first(role, "role", "name", "type")
    if not role and value.get("type") in {"user", "assistant", "system", "tool", "tool_call", "tool_result"}:
        role = "tool" if value["type"].startswith("tool_") else value["type"]
    return str(role) if role else None


def extract_content(value: dict[str, Any]) -> str:
    for key in ("content", "text", "message", "body", "value"):
        if key in value:
            text = flatten_content(value[key])
            if text:
                return text
    if "args" in value or "input" in value:
        return canonical_json(value)
    return ""


def flatten_content(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(part for item in value if (part := flatten_content(item)))
    if isinstance(value, dict):
        kind = value.get("kind")
        data = value.get("data")
        if kind == "thinking":
            return ""
        if kind == "text":
            return flatten_content(data)
        if kind == "toolUse" and isinstance(data, dict):
            return f"[tool:{data.get('name', 'unknown')}] {canonical_json(data.get('input', {}))}"
        if kind == "toolResult" and isinstance(data, dict):
            return f"[tool-result:{data.get('toolUseId', 'unknown')}] {flatten_content(data.get('content'))}"
        for key in ("text", "content", "value", "input_text", "output_text"):
            if key in value:
                return flatten_content(value[key])
        if "args" in value or "input" in value:
            return canonical_json(value)
    return ""


def first(value: dict[str, Any], *keys: str) -> Any:
    return next((value[key] for key in keys if key in value and value[key] is not None), None)


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def within_roots(path: Path, roots: tuple[Path, ...]) -> bool:
    resolved = path.resolve()
    return any(resolved == root.resolve() or root.resolve() in resolved.parents for root in roots)


def positive_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def verify_source_event(event: Event) -> bool:
    """Resolve an event citation back into the current source file and verify its hash."""
    if not event.source_uri or not event.source_record:
        return False
    path = Path(event.source_uri)
    if not path.exists():
        return False
    try:
        target = resolve_locator(path, event.source_record)
    except (OSError, ValueError, KeyError, IndexError, json.JSONDecodeError):
        return False
    return hashlib.sha256(canonical_json(target).encode()).hexdigest() == event.source_hash


def verify_source_events(events: list[Event]) -> list[int]:
    """Batch verification that reads and parses every source file only once."""
    failures: list[int] = []
    grouped: dict[str, list[Event]] = defaultdict(list)
    for event in events:
        if not event.source_uri:
            failures.append(event.id)
        else:
            grouped[event.source_uri].append(event)
    for source_uri, source_events in grouped.items():
        path = Path(source_uri)
        try:
            if path.suffix.lower() == ".jsonl":
                # JSON strings may contain Unicode line separators; only LF delimits JSONL records.
                loaded: Any = [json.loads(line) if line.strip() else None for line in path.read_text(encoding="utf-8").split("\n")]
            else:
                loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            failures.extend(event.id for event in source_events)
            continue
        for event in source_events:
            try:
                target = resolve_loaded(loaded, event.source_record or "", path.suffix.lower() == ".jsonl")
                verified = hashlib.sha256(canonical_json(target).encode()).hexdigest() == event.source_hash
            except (ValueError, KeyError, IndexError, TypeError):
                verified = False
            if not verified:
                failures.append(event.id)
    return failures


def resolve_loaded(value: Any, locator: str, jsonl: bool) -> Any:
    if jsonl:
        head, _, suffix = locator.partition("/")
        line_number = int(head.split(":", 1)[1])
        target = value[line_number - 1]
        parts = suffix.split("/") if suffix else []
    else:
        target = value
        parts = [part for part in locator.split("/") if part]
    for part in parts:
        target = target[int(part)] if isinstance(target, list) else target[part]
    return target


def resolve_locator(path: Path, locator: str) -> Any:
    if locator.startswith("line:"):
        head, _, suffix = locator.partition("/")
        line_number = int(head.split(":", 1)[1])
        lines = path.read_text(encoding="utf-8").split("\n")
        value = json.loads(lines[line_number - 1])
        parts = suffix.split("/") if suffix else []
    else:
        value = json.loads(path.read_text(encoding="utf-8"))
        parts = [part for part in locator.split("/") if part]
    for part in parts:
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value
