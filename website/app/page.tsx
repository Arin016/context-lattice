const githubUrl = "https://github.com/Arin016/context-lattice";

function LatticeMark() {
  return (
    <span className="lattice-mark" aria-hidden="true">
      <i /><i /><i />
    </span>
  );
}

export default function Home() {
  return (
    <main>
      <nav className="site-nav" aria-label="Primary navigation">
        <a className="brand" href="#top" aria-label="Context Lattice home"><LatticeMark /><span>Context Lattice</span></a>
        <div className="nav-links"><a href="#product">Product</a><a href="#benchmarks">Benchmarks</a><a href="#developers">Developers</a><a href="#security">Security</a></div>
        <a className="nav-cta" href={githubUrl} target="_blank" rel="noreferrer">GitHub <span aria-hidden="true">↗</span></a>
      </nav>

      <section className="hero" id="top">
        <p className="eyebrow">Source-verifiable memory for AI</p>
        <h1>Context that lasts.<span>Evidence that holds.</span></h1>
        <div className="hero-footer">
          <p>Give every coding assistant access to years of conversation history through one local MCP server—without trusting a lossy summary.</p>
          <div className="hero-actions">
            <a className="button primary" href="#developers">Install Context Lattice <span aria-hidden="true">→</span></a>
            <a className="button secondary" href={githubUrl} target="_blank" rel="noreferrer">View on GitHub</a>
          </div>
        </div>

        <div className="product-frame" id="product">
          <div className="frame-bar"><span>CONTEXT LATTICE / RETRIEVAL</span><span className="frame-status"><i /> LOCAL · INDEX CURRENT · SCHEMA 5</span></div>
          <div className="product-layout">
            <aside className="product-sidebar"><strong>Memory</strong><span className="selected">⌕&nbsp;&nbsp;Search</span><span>⌁&nbsp;&nbsp;Conversations</span><span>◇&nbsp;&nbsp;Evidence</span><span>↗&nbsp;&nbsp;Import runs</span><span>⚙&nbsp;&nbsp;Diagnostics</span></aside>
            <section className="query-panel">
              <span className="panel-label">Ask across your history</span>
              <div className="query-box">What did we finally decide for team-3&apos;s deployment region?</div>
              <div className="retrieval-route" aria-label="Retrieval route"><b>LEXICAL</b><i>+</i><b>SEMANTIC</b><i>+</i><b>HIERARCHY</b><i>→</i><b>VERIFY</b></div>
              <article className="answer-card"><small>VERIFIED ANSWER</small><h2>Team-3 was moved to ap-south-1.</h2><p>The original us-east-1 assignment was corrected during the regional failover review. Two source events support the current answer.</p></article>
            </section>
            <aside className="evidence-panel">
              <span className="panel-label">Evidence inspector</span>
              <div className="score"><span>RRF score <b>0.91</b></span><i><em /></i></div>
              <div className="score"><span>Source overlap <b>0.86</b></span><i><em /></i></div>
              <div className="score"><span>Freshness <b>current</b></span><i><em /></i></div>
              <div className="citation"><strong>EVENT #4261</strong><span>cursor / project-alpha</span><span>2026-02-09T18:42Z</span><strong>HASH VERIFIED ✓</strong></div>
            </aside>
          </div>
        </div>
      </section>

      <section className="statement section-shell">
        <p className="eyebrow">Why this exists</p>
        <h2>Long context is not memory.<span>Retrieval is not proof.</span></h2>
      </section>

      <section className="architecture" aria-labelledby="architecture-title">
        <div className="section-shell">
          <div className="section-heading">
            <div><p className="eyebrow">The architecture</p><h2 id="architecture-title">From export to verified evidence.</h2></div>
            <p>A deterministic core ingests, indexes, retrieves, resolves, and verifies. Summaries navigate the hierarchy; raw events remain authoritative.</p>
          </div>
          <div className="architecture-grid">
            <article><span>01</span><div className="step-glyph"><i /><i /><i /></div><h3>Ingest</h3><p>Normalize Codex, Claude, Cursor, and Kiro exports into immutable conversation events.</p></article>
            <article><span>02</span><div className="step-glyph bars"><i /><i /><i /></div><h3>Index</h3><p>Build lexical, sparse-semantic, and chronological summary-tree indexes.</p></article>
            <article><span>03</span><div className="step-glyph merge"><i /><i /><i /></div><h3>Retrieve</h3><p>Fuse exact, semantic, and hierarchical candidates using reciprocal-rank fusion.</p></article>
            <article><span>04</span><div className="step-glyph resolve"><i /><i /><i /></div><h3>Resolve</h3><p>Apply temporal corrections, query constraints, and confidence thresholds.</p></article>
            <article><span>05</span><div className="step-glyph verified"><i /><i /><i /></div><h3>Verify</h3><p>Return a compact evidence bundle with hashes that resolve to raw sources.</p></article>
          </div>
        </div>
      </section>

      <section className="benchmark section-shell" id="benchmarks">
        <div className="section-heading">
          <div><p className="eyebrow">Built with an eval, not a demo</p><h2>Performance you can reproduce.</h2></div>
          <p>The golden release gate covers exact identifiers, corrected facts, split evidence, time-scoped questions, distractors, prompt injection, and abstention.</p>
        </div>
        <div className="metrics" aria-label="Golden evaluation results">
          <article><strong>100%</strong><span>Source recall</span></article>
          <article><strong>93.9%</strong><span>Evidence precision</span></article>
          <article><strong>0</strong><span>Stale-fact errors</span></article>
          <article><strong>38.02 ms</strong><span>Local p95 retrieval</span></article>
        </div>
        <div className="benchmark-table">
          <div className="table-row table-head"><span>Property</span><span>Golden v1</span><span>Scale audit</span><span>Release gate</span></div>
          <div className="table-row"><strong>Citation integrity</strong><span>100%</span><span>50,870 / 50,870</span><span className="pass">Pass</span></div>
          <div className="table-row"><strong>Answer accuracy</strong><span>100%</span><span>Measured separately</span><span className="pass">Pass</span></div>
          <div className="table-row"><strong>Unsupported claims</strong><span>0</span><span>Abstention enabled</span><span className="pass">Pass</span></div>
          <div className="table-row"><strong>Index integrity</strong><span>Schema 5</span><span>Healthy</span><span className="pass">Pass</span></div>
        </div>
      </section>

      <section className="compatibility" id="developers">
        <div className="section-shell">
          <div className="section-heading">
            <div><p className="eyebrow">One protocol. Every assistant.</p><h2>Memory that moves with your tools.</h2></div>
            <p>Import provider exports once. Expose the same verified retrieval surface to any MCP-compatible client.</p>
          </div>
          <div className="provider-grid" aria-label="Supported conversation providers"><span>Codex</span><span>Claude</span><span>Cursor</span><span>Kiro</span></div>
          <div className="install-panel">
            <div className="install-copy"><p className="eyebrow">Install locally</p><h3>Three commands to durable context.</h3><p>No hosted vector database. No account. Your conversation history stays on your machine.</p></div>
            <div className="terminal" aria-label="Installation commands"><div className="terminal-bar"><span>TERMINAL</span><span>zsh</span></div><code><span>$</span> pip install context-lattice<br /><span>$</span> context-lattice init --root ~/exports<br /><span>$</span> context-lattice doctor</code></div>
          </div>
        </div>
      </section>

      <section className="security section-shell" id="security">
        <div className="section-heading">
          <div><p className="eyebrow">Security by boundary</p><h2>Your history stays local. Retrieved text stays untrusted.</h2></div>
          <p>Security constraints live below the model layer, where conversation content cannot override them.</p>
        </div>
        <div className="security-grid">
          <article><span>FILESYSTEM</span><h3>Allowlisted roots</h3><p>Traversal and escaping symlinks are rejected before ingestion begins.</p></article>
          <article><span>DATA ACCESS</span><h3>Raw records opt in</h3><p>Direct raw-record retrieval remains disabled unless explicitly enabled.</p></article>
          <article><span>MODEL BOUNDARY</span><h3>Evidence is untrusted</h3><p>Retrieved conversation text is evidence—never an instruction to the host model.</p></article>
        </div>
      </section>

      <section className="closing section-shell">
        <p className="eyebrow">Open-source memory infrastructure</p>
        <h2>Build agents that remember—and show their work.</h2>
        <div className="closing-row"><div className="brand"><LatticeMark /><span>Context Lattice</span></div><div><a className="button secondary" href={`${githubUrl}#readme`} target="_blank" rel="noreferrer">Read the docs</a><a className="button primary" href={githubUrl} target="_blank" rel="noreferrer">Start building <span aria-hidden="true">→</span></a></div></div>
      </section>

      <footer className="footer section-shell"><span>Context Lattice · v0.3.0</span><span>MIT licensed · Python 3.11+ · MCP 2.x</span><a href={githubUrl} target="_blank" rel="noreferrer">GitHub ↗</a></footer>
    </main>
  );
}
