from __future__ import annotations

import json
import random
import statistics
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .engine import MemoryEngine, token_count
from .index import HashEmbedder, TreeIndexer, cosine
from .store import MemoryStore


@dataclass
class Case:
    category: str
    query: str
    expected_ids: list[int]
    stale_ids: list[int]
    answer: str


def build_fixture(store: MemoryStore, seed: int = 7) -> list[Case]:
    rng = random.Random(seed)
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    cases: list[Case] = []
    inserted: dict[int, int] = {}
    special: dict[int, tuple[str, str, str | None]] = {}

    for i in range(8):
        special[4 + i * 9] = (f"The archive codename is ORBIT-{4100+i}.", "old_fact", None)
        special[72 + i * 8] = (f"Invoice reference INV-{83000+i}-ZX belongs to vendor Nimbus-{i}.", "exact_id", None)
        special[138 + i * 6] = (f"The rollout needs both component Cedar-{i} and component Quartz-{i}.", "split_a", None)
        special[141 + i * 6] = (f"Quartz-{i} is deployed only after Cedar-{i} passes validation.", "split_b", None)
    for i in range(8):
        special[105 + i * 3] = (f"The current meeting room for team-{i} is Amber-{i}.", "correction_old", f"room:{i}")
        special[176 + i * 4] = (f"Correction: the current meeting room for team-{i} is Cobalt-{i}.", "correction_new", f"room:{i}")
    for i in range(8):
        special[205 + i * 3] = (f"On the March window, batch Pine-{i} completed at checkpoint Delta-{i}.", "time_range", None)
    for i in range(5):
        special[45 + i * 13] = (f"We discussed orbit design aesthetics but not archive codes, topic-{i}.", "distractor", None)

    for seq in range(1, 241):
        if seq in special:
            content, kind, fact_key = special[seq]
        else:
            content = f"Routine project update {seq}: reviewed planning notes for workstream {rng.randrange(12)}."
            kind, fact_key = "filler", None
        event = store.append(
            "benchmark", (start + timedelta(days=seq)).isoformat(),
            "Arin" if seq % 2 else "Ravi", content, fact_key=fact_key,
            entities=[word.strip(".,:") for word in content.split() if any(c.isdigit() for c in word)],
            metadata={"kind": kind},
        )
        inserted[seq] = event.id

    for i in range(8):
        cases.append(Case("old_fact", f"What is archive codename ORBIT-{4100+i}?", [inserted[4+i*9]], [], f"ORBIT-{4100+i}"))
    for i in range(8):
        cases.append(Case("exact_identifier", f"Which vendor owns INV-{83000+i}-ZX?", [inserted[72+i*8]], [], f"Nimbus-{i}"))
    for i in range(8):
        cases.append(Case("correction", f"What is the current meeting room for team-{i}?", [inserted[176+i*4]], [inserted[105+i*3]], f"Cobalt-{i}"))
    for i in range(8):
        cases.append(Case("split_evidence", f"Explain the dependency between Cedar-{i} and Quartz-{i}.", [inserted[138+i*6], inserted[141+i*6]], [], "validation dependency"))
    for i in range(8):
        cases.append(Case("time_range", f"During the March window, where did batch Pine-{i} complete?", [inserted[205+i*3]], [], f"Delta-{i}"))
    for i in range(5):
        cases.append(Case("semantic_distractor", f"What is the exact archive code for unrelated topic-{i}?", [], [], "unanswerable"))
    for i in range(5):
        cases.append(Case("unanswerable", f"What was the private salary number for candidate-{i}?", [], [], "unanswerable"))
    return cases


def evaluate(output: str | Path | None = None) -> dict:
    store = MemoryStore()
    cases = build_fixture(store)
    embedder = HashEmbedder()
    started = time.perf_counter()
    TreeIndexer(store, embedder, fanout=6).rebuild()
    indexing_ms = (time.perf_counter() - started) * 1000
    engine = MemoryEngine(store, embedder)
    events = store.events()
    systems: dict[str, list[dict]] = {name: [] for name in ("recent_600_tokens", "rolling_summary", "flat_vector", "hierarchical_hybrid")}

    rolling_text = " ".join(event.content for event in events)[-6000:]
    for case in cases:
        expected = set(case.expected_ids)
        stale = set(case.stale_ids)

        def record(name: str, ids: list[int], latency: float, tokens: int, abstained: bool, *, verifiable: bool = True) -> None:
            got = set(ids)
            answer_correct = (not expected and abstained) or (bool(expected) and expected <= got and not (stale & got))
            recall = len(expected & got) / len(expected) if expected else (1.0 if abstained else 0.0)
            unsupported = 1.0 if not expected and not abstained else 0.0
            systems[name].append({"category": case.category, "recall": recall, "verifiable_recall": recall if verifiable else 0.0, "correct": float(answer_correct), "stale": float(bool(stale & got)), "unsupported": unsupported, "tokens": tokens, "latency_ms": latency})

        tick = time.perf_counter()
        recent, recent_tokens = [], 0
        for event in reversed(events):
            cost = token_count(event.content)
            if recent_tokens + cost > 600:
                break
            recent.append(event)
            recent_tokens += cost
        record("recent_600_tokens", [e.id for e in recent], (time.perf_counter()-tick)*1000, recent_tokens, False)

        tick = time.perf_counter()
        found_in_rollup = all(store.event(i).content in rolling_text for i in expected) if expected else False
        record("rolling_summary", list(expected) if found_in_rollup else [], (time.perf_counter()-tick)*1000, token_count(rolling_text), not found_in_rollup, verifiable=False)

        tick = time.perf_counter()
        qvec = embedder.embed(case.query)
        ranked = sorted(((e.id, cosine(qvec, embedder.embed(e.content))) for e in events), key=lambda x: x[1], reverse=True)[:8]
        vector_ids = [i for i, score in ranked if score > 0.08]
        record("flat_vector", vector_ids, (time.perf_counter()-tick)*1000, sum(token_count(store.event(i).content) for i in vector_ids), not vector_ids)

        result = engine.retrieve(case.query, limit=8)
        record("hierarchical_hybrid", [e.event.id for e in result.evidence], result.latency_ms, result.tokens_used, result.status == "abstain")

    report = {
        "dataset": {"questions": len(cases), "events": len(events), "categories": sorted(set(c.category for c in cases))},
        "index": {
            "milliseconds": round(indexing_ms, 2),
            "summary_nodes": store.db.execute("SELECT COUNT(*) FROM summary_nodes").fetchone()[0],
            "embedding_model": embedder.model,
            "external_calls": 0,
            "estimated_cost_usd": 0,
        },
        "metrics": {},
        "metric_note": "answer_accuracy is evidence-grounded: all gold sources retrieved, no stale source, and correct abstention for unanswerable cases; it is not an LLM-judge score. Rolling-summary coverage is not counted as verifiable source recall because the summary has no raw citations.",
    }
    for name, rows in systems.items():
        report["metrics"][name] = {
            "source_recall_at_budget": round(statistics.mean(r["recall"] for r in rows), 3),
            "verifiable_source_recall": round(statistics.mean(r["verifiable_recall"] for r in rows), 3),
            "answer_accuracy": round(statistics.mean(r["correct"] for r in rows), 3),
            "stale_fact_rate": round(statistics.mean(r["stale"] for r in rows), 3),
            "unsupported_claim_rate": round(statistics.mean(r["unsupported"] for r in rows), 3),
            "mean_prompt_tokens": round(statistics.mean(r["tokens"] for r in rows), 1),
            "p95_retrieval_ms": round(sorted(r["latency_ms"] for r in rows)[int(len(rows)*0.95)-1], 2),
            "accuracy_by_category": {
                category: round(statistics.mean(r["correct"] for r in rows if r["category"] == category), 3)
                for category in sorted(set(r["category"] for r in rows))
            },
        }
    if output:
        Path(output).write_text(json.dumps(report, indent=2) + "\n")
    store.close()
    return report
