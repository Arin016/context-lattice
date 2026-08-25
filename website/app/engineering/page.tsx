import type { Metadata } from "next";
import Link from "next/link";
import { SiteFooter } from "../components/SiteFooter";
import { SiteHeader } from "../components/SiteHeader";

export const metadata: Metadata = {
  title: "Engineering — Context Lattice",
  description: "Engineering notes on source-verifiable memory, retrieval, indexing, reliability, and MCP interoperability.",
};

const notes = [
  { date: "Aug 25, 2026", category: "Architecture", title: "Why summaries should be indexes—not sources of truth", href: "#lossless-memory" },
  { date: "Aug 25, 2026", category: "Retrieval", title: "Exact identifiers are a separate retrieval problem", href: "#exact-identifiers" },
  { date: "Aug 25, 2026", category: "Correctness", title: "Representing correction chains without rewriting history", href: "#temporal-corrections" },
  { date: "Aug 25, 2026", category: "Reliability", title: "What Windows taught us about cross-process SQLite locks", href: "#portable-locking" },
  { date: "Aug 25, 2026", category: "Indexing", title: "Index coverage is not the same as non-empty postings", href: "#index-coverage" },
  { date: "Aug 25, 2026", category: "Interoperability", title: "Why MCP is the compatibility boundary", href: "#mcp-boundary" },
];

export default function EngineeringPage() {
  return (
    <main className="editorial-page">
      <SiteHeader theme="light" />
      <header className="publication-hero editorial-shell">
        <div><p className="editorial-kicker">Engineering</p><h1>Building memory systems that can show their work.</h1></div>
        <div><p>Notes from designing, evaluating, and hardening Context Lattice—from immutable storage to retrieval failure handling.</p><div className="publication-actions"><a href="https://github.com/Arin016/context-lattice" target="_blank" rel="noreferrer">Explore the code</a><Link href="/docs">Developer docs</Link></div></div>
      </header>

      <section className="featured-note editorial-shell" id="lossless-memory">
        <div className="feature-illustration" aria-label="A hierarchy drilling down to immutable source evidence"><div className="tree-level"><i /></div><div className="tree-level"><i /><i /></div><div className="tree-level"><i /><i /><i /><i /></div><div className="raw-line">RAW EVIDENCE · HASH VERIFIED</div></div>
        <article><p className="editorial-kicker">Featured · Architecture</p><h2>Why summaries should be indexes—not sources of truth</h2><p className="feature-lede">Long conversations need abstraction. But every abstraction removes detail. The system becomes safer when summaries help decide where to look, while raw events remain the only authority.</p><div className="feature-body"><p>Context Lattice stores conversation events append-only, then builds a chronological summary hierarchy above them. Retrieval can enter at any level, but it must drill down before returning evidence.</p><p>This separation makes summaries disposable. They can be rebuilt, versioned, or replaced without changing the record the answer ultimately cites.</p></div></article>
      </section>

      <section className="notes-index editorial-shell" aria-labelledby="notes-title">
        <h2 id="notes-title">Engineering notes</h2>
        <div className="notes-list">
          {notes.map((note) => <a href={note.href} className="note-row" key={note.href}><span>{note.date}</span><span>{note.category}</span><strong>{note.title}</strong><span aria-hidden="true">↗</span></a>)}
        </div>
      </section>

      <section className="engineering-details editorial-shell">
        <article id="exact-identifiers"><span>RETRIEVAL</span><h2>Exact identifiers are a separate retrieval problem.</h2><p>Embeddings are useful when meaning matters more than spelling. Invoice IDs, commit hashes, ticket numbers, and region names invert that assumption. Context Lattice detects identifier-shaped terms, requires literal overlap, and prevents semantically similar distractors from outranking the exact source.</p></article>
        <article id="temporal-corrections"><span>CORRECTNESS</span><h2>Corrections should supersede—not erase.</h2><p>An append-only store preserves both the original fact and the event that corrected it. Current-state questions focus on the newest supported value. Historical questions retain access to the earlier statement and its timestamp.</p></article>
        <article id="portable-locking"><span>RELIABILITY</span><h2>Portable locks must respect platform semantics.</h2><p>POSIX and Windows disagree about what can be read while a byte range is locked. The maintenance lock uses metadata to initialize its lock byte, then applies non-blocking native locking without touching a region another process may hold.</p></article>
        <article id="index-coverage"><span>INDEXING</span><h2>Empty vectors still need coverage records.</h2><p>A valid event can produce zero sparse features. Counting posting rows therefore cannot prove an index is complete. A dedicated coverage ledger records every indexed event independently of the features it produced.</p></article>
        <article id="mcp-boundary"><span>INTEROPERABILITY</span><h2>MCP keeps memory independent of the model.</h2><p>The storage and retrieval engine does not depend on a particular assistant. MCP exposes a stable tool boundary, letting Codex, Claude, Cursor, Kiro, and future clients share the same local evidence store.</p></article>
      </section>
      <SiteFooter theme="light" />
    </main>
  );
}
