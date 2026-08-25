import type { Metadata } from "next";
import { SiteFooter } from "../components/SiteFooter";
import { SiteHeader } from "../components/SiteHeader";

export const metadata: Metadata = {
  title: "Research & Evaluations — Context Lattice",
  description: "Evaluation methodology and measured findings for source-verifiable long-term conversation memory.",
};

const dimensions = [
  ["Correctness", "Can an answer resolve to the exact immutable source event?"],
  ["Retrieval quality", "Does the system find old, split, corrected, and identifier-heavy evidence?"],
  ["Reliability", "Does indexing remain deterministic, complete, and recoverable across platforms?"],
  ["Security", "Can hostile conversation content cross the evidence boundary?"],
  ["Compatibility", "Can the same memory store serve different providers through one protocol?"],
];

export default function ResearchPage() {
  return (
    <main className="editorial-page">
      <SiteHeader theme="light" />
      <header className="research-hero editorial-shell"><h1>Research &amp;<br />evaluations</h1><div><p>We evaluate Context Lattice as a retrieval system, not as a convincing demo. The goal is to measure whether the right evidence survives distance, correction, ambiguity, and adversarial noise.</p><p className="research-links"><a href="#program">Evaluation program</a><a href="#findings">Findings</a><a href="#artifacts">Artifacts</a></p></div></header>

      <section className="research-program editorial-shell" id="program">
        <p className="editorial-kicker">Evaluation program</p>
        <div className="research-dimensions">{dimensions.map(([title,copy],index)=><article key={title}><span>0{index+1}</span><h2>{title}</h2><p>{copy}</p></article>)}</div>
      </section>

      <section className="findings-block" id="findings"><div className="editorial-shell"><div className="findings-heading"><p className="editorial-kicker">Golden v1 · Release gate</p><h2>Evidence first. Abstention included.</h2><p>Twelve manually reviewed scenarios test the failure modes that flat retrieval and rolling summaries routinely hide.</p></div><div className="light-metrics"><article><strong>100%</strong><span>Source recall</span></article><article><strong>93.9%</strong><span>Evidence precision</span></article><article><strong>95.8%</strong><span>MRR</span></article><article><strong>0</strong><span>Unsupported claims</span></article></div><div className="scenario-list"><span>Exact identifiers</span><span>Later corrections</span><span>Split evidence</span><span>Historical queries</span><span>Time ranges</span><span>Semantic distractors</span><span>Unanswerable prompts</span><span>Prompt injection</span></div></div></section>

      <section className="scale-audit editorial-shell"><div><p className="editorial-kicker">Local compatibility audit</p><h2>50,870 events across real provider exports.</h2></div><div className="audit-grid"><article><strong>20.18 s</strong><span>Full index build</span></article><article><strong>17.96 ms</strong><span>Retrieval p50</span></article><article><strong>38.02 ms</strong><span>Retrieval p95</span></article><article><strong>624.1 MiB</strong><span>Database size</span></article></div><p className="method-note">The strict sampled identifier diagnostic recovered the exact originating event in 24 of 50 queries. Duplicate evidence may support the same fact, so this diagnostic is reported separately from the golden source-recall contract.</p></section>

      <section className="research-artifacts editorial-shell" id="artifacts"><h2>Evaluation artifacts</h2><a href="https://github.com/Arin016/context-lattice/blob/main/context_lattice/data/golden-v1.json" target="_blank" rel="noreferrer"><span>Dataset</span><strong>Golden evaluation corpus v1</strong><em>JSON ↗</em></a><a href="https://github.com/Arin016/context-lattice/blob/main/docs/GOLDEN_EVAL.md" target="_blank" rel="noreferrer"><span>Methodology</span><strong>Labels, metrics, and thresholds</strong><em>Read ↗</em></a><a href="https://github.com/Arin016/context-lattice/blob/main/docs/LOCAL_COMPATIBILITY_AUDIT.md" target="_blank" rel="noreferrer"><span>Audit</span><strong>Local provider compatibility results</strong><em>Read ↗</em></a></section>
      <SiteFooter theme="light" />
    </main>
  );
}
