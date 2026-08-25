import type { Metadata } from "next";
import { SiteFooter } from "../components/SiteFooter";
import { SiteHeader } from "../components/SiteHeader";

export const metadata: Metadata = {
  title: "Documentation — Context Lattice",
  description: "Install Context Lattice, import provider exports, verify system health, and connect any MCP-compatible assistant.",
};

function CodeBlock({ children }: { children: React.ReactNode }) {
  return <pre className="docs-code"><code>{children}</code></pre>;
}

export default function DocsPage() {
  return (
    <main>
      <SiteHeader />
      <header className="docs-hero section-shell"><p className="eyebrow">Documentation</p><h1>Get from export to verified retrieval.</h1><p>Context Lattice runs locally, stores memory in SQLite, and exposes five tools through MCP. The quickstart below uses the packaged CLI.</p></header>
      <div className="docs-layout section-shell">
        <aside className="docs-nav"><strong>Get started</strong><a href="#requirements">Requirements</a><a href="#install">Install</a><a href="#initialize">Initialize</a><a href="#verify">Verify health</a><strong>MCP</strong><a href="#connect">Connect a client</a><a href="#tools">Available tools</a><strong>Operations</strong><a href="#limits">Security limits</a><a href="#evaluate">Run evaluations</a></aside>
        <article className="docs-content">
          <section id="requirements"><p className="docs-overline">Get started</p><h2>Requirements</h2><p>Use Python 3.11 or newer on Linux, macOS, or Windows. SQLite must include FTS5 support, which is present in standard modern Python distributions.</p></section>
          <section id="install"><h2>Install</h2><p>Install the current package from the cloned repository or a built wheel.</p><CodeBlock><span>$</span> python -m pip install -e &quot;.[dev]&quot;</CodeBlock></section>
          <section id="initialize"><h2>Initialize memory</h2><p>Point the initializer at one or more conversation export roots. It creates the local database and prints a ready-to-paste MCP configuration.</p><CodeBlock><span>$</span> context-lattice init --root /path/to/conversation/exports</CodeBlock></section>
          <section id="verify"><h2>Verify system health</h2><p>The doctor checks schema compatibility, SQLite integrity, foreign keys, index coverage, FTS5, and MCP compatibility.</p><CodeBlock><span>$</span> context-lattice doctor</CodeBlock></section>
          <section id="connect"><p className="docs-overline">MCP</p><h2>Connect a client</h2><p>Use the configuration printed by <code>context-lattice init</code>. Every connected client reaches the same local evidence store through the Context Lattice MCP server.</p><CodeBlock>{`{
  "mcpServers": {
    "context-lattice": {
      "command": "context-lattice-mcp"
    }
  }
}`}</CodeBlock></section>
          <section id="tools"><h2>Available tools</h2><div className="tool-list"><div><code>memory_sync</code><span>Import and index configured conversation exports.</span></div><div><code>memory_search</code><span>Return a bounded, scored evidence bundle.</span></div><div><code>memory_resolve_citation</code><span>Verify and resolve a citation to its source.</span></div><div><code>memory_status</code><span>Inspect index freshness and provider coverage.</span></div><div><code>memory_get_raw</code><span>Retrieve raw records only when explicitly enabled.</span></div></div></section>
          <section id="limits"><p className="docs-overline">Operations</p><h2>Security limits</h2><p>Import and query ceilings can be tuned with environment variables while retaining bounded behavior.</p><CodeBlock>{`CONTEXT_LATTICE_MAX_FILES=100000
CONTEXT_LATTICE_MAX_FILE_BYTES=134217728
CONTEXT_LATTICE_MAX_RECORD_BYTES=8388608
CONTEXT_LATTICE_MAX_CONTENT_CHARS=2000000
CONTEXT_LATTICE_ALLOW_RAW=0`}</CodeBlock></section>
          <section id="evaluate"><h2>Run the release gate</h2><p>The packaged golden suite exits non-zero when retrieval quality, citation integrity, or contradiction handling falls below its versioned thresholds.</p><CodeBlock><span>$</span> context-lattice golden-eval</CodeBlock></section>
        </article>
      </div>
      <SiteFooter />
    </main>
  );
}
