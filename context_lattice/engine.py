from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field

from .index import STOP, TOKEN, HashEmbedder, cosine
from .store import Event, MemoryStore

IDENTIFIER = re.compile(r"\b[a-z][a-z0-9]*(?:[-_][a-z0-9]+)+\b", re.I)


@dataclass(frozen=True)
class Evidence:
    event: Event
    score: float
    methods: tuple[str, ...]

    @property
    def citation(self) -> str:
        if self.event.source_uri and self.event.source_record:
            return (
                f"{self.event.source_type}:{self.event.source_uri}"
                f"#{self.event.source_record}@{self.event.source_hash[:12]}"
            )
        return f"event:{self.event.id}@{self.event.source_hash[:12]}"


@dataclass
class RetrievalResult:
    query: str
    evidence: list[Evidence]
    status: str
    confidence: float
    tokens_used: int
    latency_ms: float
    trace: dict = field(default_factory=dict)

    def evidence_bundle(self) -> str:
        if not self.evidence:
            return "ABSTAIN: no sufficiently supported evidence"
        return "\n".join(
            f"[{item.citation}] {item.event.occurred_at} {item.event.actor}: {item.event.content}"
            for item in self.evidence
        )


class MemoryEngine:
    def __init__(self, store: MemoryStore, embedder: HashEmbedder | None = None) -> None:
        self.store = store
        self.embedder = embedder or HashEmbedder()

    def retrieve(self, query: str, limit: int = 8, token_budget: int = 1800) -> RetrievalResult:
        if not query.strip():
            raise ValueError("query must not be empty")
        if len(query) > 8192:
            raise ValueError("query must not exceed 8192 characters")
        if not 1 <= limit <= 32:
            raise ValueError("limit must be between 1 and 32")
        if not 128 <= token_budget <= 16_000:
            raise ValueError("token_budget must be between 128 and 16000")
        started = time.perf_counter()
        lexical = self._lexical(query, max(limit * 3, 12))
        semantic = self._semantic(query, "event", max(limit * 3, 12))
        hierarchical, branches = self._hierarchical(query, max(limit * 2, 8))
        rankings = {"lexical": lexical, "semantic": semantic, "hierarchical": hierarchical}
        fused, methods = rrf(rankings)
        disagreement = pairwise_disagreement([set(x[:limit]) for x in rankings.values()])

        expanded = False
        if disagreement > 0.72 or not fused:
            expanded = True
            lexical = self._lexical(query, limit * 6)
            semantic = self._semantic(query, "event", limit * 6)
            hierarchical, branches = self._hierarchical(query, limit * 4, beam=5)
            rankings = {"lexical": lexical, "semantic": semantic, "hierarchical": hierarchical}
            fused, methods = rrf(rankings)

        historical = bool(re.search(r"\b(previous|original|before|old|formerly|at the time)\b", query.lower()))
        current = self.store.latest_fact_event_ids()
        query_identifiers = identifiers(query)
        if not historical:
            fused = sorted(fused, key=lambda item: (item[0] not in current, -item[1]))

        identifier_candidates = {
            event_id for event_id, _ in fused
            if query_identifiers & identifiers(self.store.event(event_id).content)
        }
        if query_identifiers:
            fused = [item for item in fused if item[0] in identifier_candidates]

        explanation_query = bool(re.search(r"\b(why|reason|cause|caused|explain)\b", query.lower()))
        if explanation_query:
            existing = {event_id for event_id, _ in fused}
            contextual = []
            for event_id, score in fused[:3]:
                event = self.store.event(event_id)
                if not event.fact_key and "correction" not in event.content.lower():
                    continue
                for neighbor in self.store.events_in_range(
                    event.conversation_id, max(1, event.seq - 2), event.seq + 1
                ):
                    methods.setdefault(neighbor.id, set()).add("context")
                    if neighbor.id not in existing:
                        contextual.append((neighbor.id, score * 0.75))
                        existing.add(neighbor.id)
            fused.extend(contextual)

        focus_fact_key = None
        if not explanation_query and re.search(r"\b(current|latest|now)\b", query.lower()):
            focus_fact_key = next(
                (self.store.event(event_id).fact_key for event_id, _ in fused if self.store.event(event_id).fact_key),
                None,
            )

        evidence: list[Evidence] = []
        used = 0
        query_terms = useful_terms(query)
        selected_term_sets: list[set[str]] = []
        for event_id, score in fused:
            event = self.store.event(event_id)
            event_methods = methods[event_id]
            if event_methods == {"hierarchical"} and term_overlap(query_terms, useful_terms(event.content)) == 0:
                continue
            cost = token_count(event.content) + 18
            if used + cost > token_budget:
                continue
            if not historical and event.fact_key and event_id not in current:
                continue
            if focus_fact_key and event.fact_key != focus_fact_key:
                continue
            event_terms = set(useful_terms(event.content))
            overlap = term_overlap(query_terms, list(event_terms))
            event_ids = identifiers(event.content)
            if overlap <= 0.2 and "context" not in event_methods and not (query_identifiers & event_ids):
                continue
            if event_methods == {"hierarchical"} and overlap < 0.25:
                continue
            if any(jaccard(event_terms, selected) >= 0.86 for selected in selected_term_sets):
                continue
            evidence.append(Evidence(event, score, tuple(sorted(event_methods))))
            selected_term_sets.append(event_terms)
            used += cost
            if len(evidence) == limit:
                break

        top_methods = len(evidence[0].methods) if evidence else 0
        confidence = min(1.0, 0.25 * top_methods + 0.35 * (1 - disagreement)) if evidence else 0.0
        top_overlap = max((term_overlap(query_terms, useful_terms(e.event.content)) for e in evidence), default=0)
        if not query_terms or top_overlap == 0:
            confidence *= 0.25
        status = "ok" if evidence and confidence >= 0.28 else "abstain"
        if status == "abstain":
            evidence = []
            used = 0
        return RetrievalResult(
            query=query, evidence=evidence, status=status, confidence=confidence,
            tokens_used=used, latency_ms=(time.perf_counter() - started) * 1000,
            trace={
                "rankings": rankings, "selected_branches": branches,
                "retriever_disagreement": round(disagreement, 3), "expanded": expanded,
                "token_budget": token_budget, "query_identifiers": sorted(query_identifiers),
                "identifier_filter_applied": bool(query_identifiers),
                "identifier_candidates": sorted(identifier_candidates),
                "explanation_context_expanded": explanation_query,
                "focus_fact_key": focus_fact_key,
            },
        )

    def _lexical(self, query: str, limit: int) -> list[int]:
        terms = useful_terms(query)
        if not terms:
            return []
        expression = " OR ".join(f'"{term}"' for term in terms)
        try:
            rows = self.store.db.execute(
                "SELECT rowid FROM events_fts WHERE events_fts MATCH ? ORDER BY bm25(events_fts) LIMIT ?",
                (expression, limit),
            )
            return [int(row[0]) for row in rows]
        except Exception:
            return []

    def _semantic(self, query: str, kind: str, limit: int) -> list[int]:
        vector = self.embedder.embed(query)
        if not vector:
            return []
        return [int(target) for target in self._semantic_targets(vector, kind, limit)]

    def _semantic_targets(
        self, vector: dict[int, float], kind: str, limit: int, *, roots_only: bool = False
    ) -> list[str]:
        if kind not in {"event", "summary"}:
            raise ValueError("semantic target kind must be event or summary")
        values = ",".join("(?,?)" for _ in vector)
        parameters: list[object] = []
        for dimension, weight in sorted(vector.items()):
            parameters.extend((dimension, weight))
        if kind == "summary":
            table = "summary_postings"
            selected_target = "n.node_id"
            summary_join = "JOIN summary_nodes n ON n.id=p.target_id"
        else:
            table = "event_postings"
            selected_target = "CAST(p.target_id AS TEXT)"
            summary_join = ""
        root_filter = """
            WHERE NOT EXISTS(
              SELECT 1 FROM summary_children c WHERE c.child_node_id=n.node_id)
        """ if roots_only else ""
        rows = self.store.db.execute(
            f"""WITH q(dimension,qweight) AS (VALUES {values})
                SELECT {selected_target} AS target,SUM(p.weight*q.qweight) AS score
                FROM {table} p JOIN q USING(dimension)
                {summary_join} {root_filter}
                GROUP BY p.target_id HAVING score>0
                ORDER BY score DESC,target LIMIT ?""",
            (*parameters, limit),
        )
        return [str(row[0]) for row in rows]

    def _hierarchical(self, query: str, limit: int, beam: int = 3) -> tuple[list[int], list[dict]]:
        qvec = self.embedder.embed(query)
        root_limit = max(beam * 4, 12)
        semantic_roots = self._semantic_targets(qvec, "summary", root_limit, roots_only=True)
        lexical_roots = self._lexical_summary_roots(query, root_limit)
        root_ids = list(dict.fromkeys((*semantic_roots, *lexical_roots)))[:root_limit]
        if not root_ids:
            return [], []
        placeholders = ",".join("?" for _ in root_ids)
        roots = self.store.db.execute(
            f"SELECT * FROM summary_nodes WHERE node_id IN ({placeholders})", root_ids
        ).fetchall()
        frontier = list(roots)
        trace = [{"root_candidates": root_ids, "semantic_roots": semantic_roots, "lexical_roots": lexical_roots}]
        leaves = []
        while frontier:
            scored = []
            vectors = self._vectors("summary", [str(row["node_id"]) for row in frontier])
            for row in frontier:
                node_vector = vectors.get(str(row["node_id"]))
                score = cosine(qvec, node_vector) if node_vector else 0.0
                score += 0.08 * term_overlap(useful_terms(query), useful_terms(row["summary"]))
                scored.append((score, row))
            chosen = sorted(scored, key=lambda item: item[0], reverse=True)[:beam]
            next_frontier = []
            for score, row in chosen:
                trace.append({"node": row["node_id"], "level": row["level"], "score": round(score, 4)})
                child_ids = [r[0] for r in self.store.db.execute(
                    "SELECT child_node_id FROM summary_children WHERE parent_node_id=? ORDER BY ordinal",
                    (row["node_id"],),
                )]
                if not child_ids:
                    leaves.append(row)
                else:
                    placeholders = ",".join("?" for _ in child_ids)
                    next_frontier.extend(self.store.db.execute(
                        f"SELECT * FROM summary_nodes WHERE node_id IN ({placeholders})", child_ids
                    ).fetchall())
            frontier = next_frontier
        candidates = []
        for leaf in leaves:
            candidates.extend(self.store.events_in_range(
                leaf["conversation_id"], leaf["start_seq"], leaf["end_seq"]
            ))
        query_terms = useful_terms(query)
        query_ids = identifiers(query)
        scored_events = []
        for event in candidates:
            score = cosine(qvec, self.embedder.embed(event.content))
            score += 0.12 * term_overlap(query_terms, useful_terms(event.content))
            if query_ids and query_ids <= identifiers(event.content):
                score += 0.5
            scored_events.append((event.id, score))
        scored_events.sort(key=lambda pair: pair[1], reverse=True)
        return [event_id for event_id, _ in scored_events[:limit]], trace

    def _lexical_summary_roots(self, query: str, limit: int) -> list[str]:
        terms = useful_terms(query)
        if not terms:
            return []
        expression = " OR ".join(f'"{term}"' for term in terms)
        try:
            rows = self.store.db.execute(
                """SELECT n.node_id FROM summaries_fts f
                   JOIN summary_nodes n ON n.id=f.rowid
                   WHERE summaries_fts MATCH ? AND NOT EXISTS(
                     SELECT 1 FROM summary_children c WHERE c.child_node_id=n.node_id)
                   ORDER BY bm25(summaries_fts) LIMIT ?""",
                (expression, limit),
            )
            return [str(row[0]) for row in rows]
        except Exception:
            return []

    def _vectors(self, kind: str, target_ids: list[str]) -> dict[str, dict[int, float]]:
        output: dict[str, dict[int, float]] = {}
        for start in range(0, len(target_ids), 900):
            batch = target_ids[start : start + 900]
            placeholders = ",".join("?" for _ in batch)
            rows = self.store.db.execute(
                f"""SELECT target_id,vector_json FROM embeddings
                    WHERE target_kind=? AND model=? AND target_id IN ({placeholders})""",
                (kind, self.embedder.model, *batch),
            )
            output.update((str(target), decode_vector(raw)) for target, raw in rows)
        return output


def useful_terms(text: str) -> list[str]:
    return list(dict.fromkeys(t for t in TOKEN.findall(text.lower()) if t not in STOP and len(t) > 1))


def identifiers(text: str) -> set[str]:
    return {token.lower() for token in IDENTIFIER.findall(text)}


def decode_vector(raw: str) -> dict[int, float]:
    return {int(index): float(value) for index, value in json.loads(raw)}


def term_overlap(left: list[str], right: list[str]) -> float:
    a, b = set(left), set(right)
    return len(a & b) / max(1, len(a))


def jaccard(left: set[str], right: set[str]) -> float:
    return len(left & right) / max(1, len(left | right))


def token_count(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def rrf(rankings: dict[str, list[int]], k: int = 60) -> tuple[list[tuple[int, float]], dict[int, set[str]]]:
    scores: dict[int, float] = {}
    methods: dict[int, set[str]] = {}
    for method, ids in rankings.items():
        for rank, event_id in enumerate(ids, 1):
            scores[event_id] = scores.get(event_id, 0.0) + 1 / (k + rank)
            methods.setdefault(event_id, set()).add(method)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True), methods


def pairwise_disagreement(sets: list[set[int]]) -> float:
    pairs = []
    for i, left in enumerate(sets):
        for right in sets[i + 1 :]:
            pairs.append(1 - len(left & right) / max(1, len(left | right)))
    return sum(pairs) / len(pairs) if pairs else 1.0
