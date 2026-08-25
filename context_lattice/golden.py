from __future__ import annotations

import json
import statistics
from importlib.resources import files
from pathlib import Path
from typing import Any

from .engine import MemoryEngine
from .index import TreeIndexer
from .store import MemoryStore


def load_suite(path: str | Path | None = None) -> dict[str, Any]:
    source = Path(path) if path else Path(str(files("context_lattice").joinpath("data/golden-v1.json")))
    suite = json.loads(source.read_text(encoding="utf-8"))
    if suite.get("schema") != "context-lattice/golden-v1":
        raise ValueError("unsupported golden evaluation schema")
    return suite


def evaluate_golden(path: str | Path | None = None) -> dict[str, Any]:
    suite = load_suite(path)
    store = MemoryStore()
    references: dict[str, int] = {}
    for event in suite["events"]:
        stored = store.append(
            event["conversation"], event["at"], event["actor"], event["content"],
            fact_key=event.get("fact_key"), entities=event.get("entities", ()),
            metadata={"golden_ref": event["ref"]},
        )
        references[event["ref"]] = stored.id
    TreeIndexer(store).rebuild()
    engine = MemoryEngine(store)
    rows: list[dict[str, Any]] = []

    for case in suite["cases"]:
        required = {references[ref] for ref in case["required"]}
        acceptable = {references[ref] for ref in case.get("acceptable", [])}
        forbidden = {references[ref] for ref in case.get("forbidden", [])}
        result = engine.retrieve(case["question"], limit=case.get("max_results", 8), token_budget=1800)
        result_ids = [item.event.id for item in result.evidence]
        result_set = set(result_ids)
        answerable = bool(required)
        recall = len(required & result_set) / len(required) if answerable else float(result.status == "abstain")
        relevant = required | acceptable
        precision = (
            len(relevant & result_set) / len(result_ids)
            if result_ids else float(not answerable and result.status == "abstain")
        )
        first_rank = next((rank for rank, event_id in enumerate(result_ids, 1) if event_id in required), None)
        reciprocal_rank = 1 / first_rank if first_rank else float(not answerable and result.status == "abstain")
        stale = bool(forbidden & result_set)
        correct = (
            required <= result_set and not stale
            if answerable else result.status == "abstain"
        )
        hierarchy_ids = set(result.trace["rankings"]["hierarchical"])
        hierarchy_hit = bool(required & hierarchy_ids) if case.get("require_hierarchy") else None
        citations_valid = all(store.verify(item.event) for item in result.evidence)
        rows.append({
            "id": case["id"], "category": case["category"], "status": result.status,
            "required": sorted(required), "retrieved": result_ids,
            "recall": recall, "precision": precision, "reciprocal_rank": reciprocal_rank,
            "correct": correct, "stale": stale, "unsupported": not answerable and result.status != "abstain",
            "citation_integrity": citations_valid, "hierarchy_hit": hierarchy_hit,
            "latency_ms": result.latency_ms, "tokens_used": result.tokens_used,
        })

    hierarchy_rows = [row for row in rows if row["hierarchy_hit"] is not None]
    metrics = {
        "source_recall_at_k": mean(row["recall"] for row in rows),
        "precision_at_k": mean(row["precision"] for row in rows),
        "mean_reciprocal_rank": mean(row["reciprocal_rank"] for row in rows),
        "case_accuracy": mean(float(row["correct"]) for row in rows),
        "stale_fact_rate": mean(float(row["stale"]) for row in rows),
        "unsupported_claim_rate": mean(float(row["unsupported"]) for row in rows),
        "citation_integrity": mean(float(row["citation_integrity"]) for row in rows),
        "hierarchy_branch_recall": mean(float(row["hierarchy_hit"]) for row in hierarchy_rows),
        "p95_retrieval_ms": percentile95([row["latency_ms"] for row in rows]),
        "mean_evidence_tokens": mean(row["tokens_used"] for row in rows),
    }
    metrics = {key: round(value, 4) for key, value in metrics.items()}
    failures = []
    for metric, threshold in suite["thresholds"].items():
        actual = metrics[metric]
        passes = actual <= threshold if metric in {"stale_fact_rate", "unsupported_claim_rate"} else actual >= threshold
        if not passes:
            failures.append({"metric": metric, "expected": threshold, "actual": actual})
    report = {
        "schema": suite["schema"], "cases": len(rows), "events": len(suite["events"]),
        "metrics": metrics, "thresholds": suite["thresholds"], "passed": not failures,
        "gate_failures": failures, "case_results": rows,
    }
    store.close()
    return report


def mean(values) -> float:
    collected = list(values)
    return statistics.mean(collected) if collected else 1.0


def percentile95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, int(len(ordered) * 0.95) - 1)] if ordered else 0.0
