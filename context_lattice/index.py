from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Mapping, Sequence

from .store import Event, MemoryStore, utc_now

TOKEN = re.compile(r"[a-z0-9][a-z0-9_-]*", re.I)
STOP = {"a", "an", "and", "are", "at", "did", "for", "from", "in", "is", "it", "of", "on", "the", "to", "was", "we", "what", "when", "where", "which", "who"}


class HashEmbedder:
    """Deterministic sparse retrieval sketch. Replaceable by an ANN embedding adapter."""

    def __init__(self, dimensions: int = 65_536, max_features: int = 96) -> None:
        self.dimensions = dimensions
        self.max_features = max_features
        self.model = f"hash-embedding-v2-d{dimensions}-f{max_features}"

    def embed(self, text: str) -> dict[int, float]:
        tokens = [t for t in TOKEN.findall(text.lower()) if t not in STOP]
        features = tokens + [f"{a}::{b}" for a, b in zip(tokens, tokens[1:])]
        vector: dict[int, float] = {}
        counts = Counter(features)
        selected = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[: self.max_features]
        for feature, count in selected:
            raw = hashlib.blake2b(feature.encode(), digest_size=8).digest()
            bucket = int.from_bytes(raw[:4], "little") % self.dimensions
            sign = 1 if raw[4] & 1 else -1
            vector[bucket] = vector.get(bucket, 0.0) + sign * (1 + math.log(count))
        norm = math.sqrt(sum(v * v for v in vector.values())) or 1.0
        return {bucket: value / norm for bucket, value in vector.items() if value}


def cosine(left: Mapping[int, float] | Sequence[float], right: Mapping[int, float] | Sequence[float]) -> float:
    if isinstance(left, Mapping) and isinstance(right, Mapping):
        smaller, larger = (left, right) if len(left) <= len(right) else (right, left)
        return sum(value * larger.get(index, 0.0) for index, value in smaller.items())
    return sum(a * b for a, b in zip(left, right))


@dataclass(frozen=True)
class Node:
    node_id: str
    conversation_id: str
    level: int
    start_seq: int
    end_seq: int
    summary: str
    source_hash: str


class TreeIndexer:
    def __init__(self, store: MemoryStore, embedder: HashEmbedder | None = None, fanout: int = 6) -> None:
        if fanout < 2:
            raise ValueError("fanout must be at least 2")
        self.store = store
        self.embedder = embedder or HashEmbedder()
        self.fanout = fanout

    def rebuild(self, conversations: Sequence[str] | None = None) -> None:
        selected = sorted(set(conversations)) if conversations else [
            str(r[0]) for r in self.store.db.execute("SELECT DISTINCT conversation_id FROM events ORDER BY conversation_id")
        ]
        try:
            self.store.clear_indexes(selected if conversations else None, commit=False)
            for conversation in selected:
                events = self.store.events(conversation)
                if not events:
                    continue
                for event in events:
                    self._put_event_embedding(event.id, event.content)
                children = [self._leaf(conversation, chunk) for chunk in chunks(events, self.fanout)]
                level = 1
                while len(children) > 1:
                    children = [self._parent(conversation, level, group) for group in chunks(children, self.fanout)]
                    level += 1
            self.store.db.execute(
                """INSERT INTO schema_metadata(key,value) VALUES('embedding_model',?)
                   ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                (self.embedder.model,),
            )
            self.store.db.commit()
        except Exception:
            self.store.db.rollback()
            raise

    def _leaf(self, conversation: str, events: list[Event]) -> Node:
        node_id = f"{conversation}:L0:{events[0].seq}-{events[-1].seq}"
        summary = self._summarize_events(events)
        source_hash = merkle_hash([event.source_hash for event in events])
        node = Node(node_id, conversation, 0, events[0].seq, events[-1].seq, summary, source_hash)
        self._insert_node(node)
        return node

    def _parent(self, conversation: str, level: int, children: list[Node]) -> Node:
        node_id = f"{conversation}:L{level}:{children[0].start_seq}-{children[-1].end_seq}"
        summary = self._summarize_children(children)
        node = Node(
            node_id, conversation, level, children[0].start_seq, children[-1].end_seq,
            summary, merkle_hash([child.source_hash for child in children]),
        )
        self._insert_node(node)
        self.store.db.executemany(
            "INSERT INTO summary_children VALUES(?,?,?)",
            ((node_id, child.node_id, i) for i, child in enumerate(children)),
        )
        return node

    def _summarize_events(self, events: list[Event]) -> str:
        parts = []
        for event in events:
            fact = f" fact={event.fact_key}" if event.fact_key else ""
            parts.append(f"#{event.seq} {event.actor}{fact}: {event.content[:140]}")
        return " | ".join(parts)[:1200]

    def _summarize_children(self, children: list[Node]) -> str:
        text = " ".join(child.summary for child in children)
        tokens = [token for token in TOKEN.findall(text.lower()) if token not in STOP]
        counts = Counter(tokens)
        identifiers = sorted({token for token in tokens if any(char.isdigit() for char in token)})[:32]
        topics = [token for token, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:64]]
        boundaries = (
            f"first[{children[0].start_seq}-{children[0].end_seq}] {children[0].summary[:180]} | "
            f"last[{children[-1].start_seq}-{children[-1].end_seq}] {children[-1].summary[-180:]}"
        )
        return f"topics: {' '.join(topics)} | identifiers: {' '.join(identifiers)} | {boundaries}"[:1200]

    def _insert_node(self, node: Node) -> None:
        cur = self.store.db.execute(
            """INSERT INTO summary_nodes
               (node_id,conversation_id,level,start_seq,end_seq,summary,summary_version,source_hash,created_at)
               VALUES(?,?,?,?,?,?,1,?,?)""",
            (node.node_id, node.conversation_id, node.level, node.start_seq, node.end_seq,
             node.summary, node.source_hash, utc_now()),
        )
        self.store.db.execute(
            "INSERT INTO summaries_fts(rowid,node_id,summary) VALUES(?,?,?)",
            (cur.lastrowid, node.node_id, node.summary),
        )
        self._put_summary_embedding(node.node_id, int(cur.lastrowid), node.summary)

    def _put_event_embedding(self, target_id: int, text: str) -> None:
        vector = self.embedder.embed(text)
        self.store.db.executemany(
            "INSERT INTO event_postings(dimension,target_id,weight) VALUES(?,?,?)",
            ((dimension, target_id, weight) for dimension, weight in vector.items()),
        )
        self.store.db.execute(
            "INSERT INTO index_coverage(event_id,model) VALUES(?,?)",
            (target_id, self.embedder.model),
        )

    def _put_summary_embedding(self, node_id: str, target_id: int, text: str) -> None:
        vector = self.embedder.embed(text)
        self.store.db.execute(
            "INSERT INTO embeddings VALUES('summary',?,?,?)",
            (node_id, json.dumps(sorted(vector.items())), self.embedder.model),
        )
        self.store.db.executemany(
            "INSERT INTO summary_postings(dimension,target_id,weight) VALUES(?,?,?)",
            ((dimension, target_id, weight) for dimension, weight in vector.items()),
        )


def chunks(items: list, size: int) -> list[list]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def merkle_hash(hashes: Sequence[str]) -> str:
    return hashlib.sha256("".join(hashes).encode()).hexdigest()
