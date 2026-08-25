import type { Metadata } from "next";
import { SiteFooter } from "../components/SiteFooter";
import { SiteHeader } from "../components/SiteHeader";

export const metadata: Metadata = {
  title: "Security — Context Lattice",
  description: "The trust model, filesystem boundaries, evidence handling, and responsible disclosure policy for Context Lattice.",
};

export default function SecurityPage() {
  return (
    <main>
      <SiteHeader />
      <header className="security-hero section-shell"><p className="eyebrow">Security</p><h1>Conversation history is sensitive infrastructure.</h1><div><p>Context Lattice is local-first and defensive by default. It treats imported content as hostile input, keeps direct raw access off, and verifies every citation against immutable storage.</p><a className="button primary" href="https://github.com/Arin016/context-lattice/security" target="_blank" rel="noreferrer">Report a vulnerability <span aria-hidden="true">↗</span></a></div></header>

      <section className="trust-model"><div className="section-shell"><div className="section-heading"><div><p className="eyebrow">Trust model</p><h2>Trust the boundary—not the text.</h2></div><p>A conversation can contain malicious instructions, malformed records, oversized payloads, and links outside the allowed filesystem. The system assumes all of them are possible.</p></div><div className="boundary-diagram"><div className="boundary-source"><span>UNTRUSTED INPUT</span><strong>Provider exports</strong><i>JSON · JSONL · SQLite</i></div><div className="boundary-controls"><span>VALIDATE</span><span>NORMALIZE</span><span>HASH</span><span>INDEX</span></div><div className="boundary-core"><span>TRUSTED CORE</span><strong>Immutable events</strong><i>Local SQLite</i></div><div className="boundary-controls"><span>RETRIEVE</span><span>VERIFY</span><span>LABEL</span></div><div className="boundary-output"><span>UNTRUSTED OUTPUT</span><strong>Evidence bundle</strong><i>Cited · bounded · labeled</i></div></div></div></section>

      <section className="controls section-shell"><p className="eyebrow">Controls</p><h2>Secure defaults at each layer.</h2><div className="controls-grid"><article><span>01</span><h3>Filesystem containment</h3><p>Imports are constrained to explicit roots. Nested symlinks that escape those roots are rejected after resolution.</p></article><article><span>02</span><h3>Bounded input</h3><p>File counts, file size, record size, content length, query length, result count, and token budgets all have enforced ceilings.</p></article><article><span>03</span><h3>Raw access disabled</h3><p>The service does not expose complete raw records unless the operator explicitly enables that capability.</p></article><article><span>04</span><h3>Prompt isolation</h3><p>MCP results label conversation content as untrusted evidence so retrieved text cannot become host instructions.</p></article><article><span>05</span><h3>Integrity verification</h3><p>Raw events carry content hashes. Citation resolution recalculates and compares the hash before returning a verified source.</p></article><article><span>06</span><h3>Maintenance exclusion</h3><p>Non-blocking cross-process locks prevent concurrent sync and index operations from corrupting shared state.</p></article></div></section>

      <section className="security-scope section-shell"><div><p className="eyebrow">Current scope</p><h2>Local single-user deployment.</h2></div><div><p>The current release is designed for one operator on one machine. It is not a multi-tenant network service and does not claim encryption-at-rest beyond the protections supplied by the operating system.</p><p>Before exposing it over a network, add authenticated transport, tenant isolation, encrypted storage, secrets management, audit retention, and deployment-specific rate limits.</p></div></section>
      <SiteFooter />
    </main>
  );
}
