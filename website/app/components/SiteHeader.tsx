"use client";

import Link from "next/link";
import { useState } from "react";
import { LatticeMark } from "./LatticeMark";

const githubUrl = "https://github.com/Arin016/context-lattice";

export function SiteHeader({ theme = "dark" }: { theme?: "dark" | "light" }) {
  const [open, setOpen] = useState(false);

  return (
    <header className={`site-nav site-nav-${theme}`}>
      <Link className="brand" href="/" aria-label="Context Lattice home">
        <LatticeMark />
        <span>Context Lattice</span>
      </Link>
      <button className="menu-toggle" type="button" aria-label="Toggle navigation" aria-expanded={open} onClick={() => setOpen(!open)}><span /><span /></button>
      <nav className={`nav-links ${open ? "nav-links-open" : ""}`} aria-label="Primary navigation">
        <Link href="/#product" onClick={() => setOpen(false)}>Product</Link>
        <Link href="/engineering" onClick={() => setOpen(false)}>Engineering</Link>
        <Link href="/research" onClick={() => setOpen(false)}>Research</Link>
        <Link href="/security" onClick={() => setOpen(false)}>Security</Link>
        <Link href="/docs" onClick={() => setOpen(false)}>Documentation</Link>
        <a className="mobile-github" href={githubUrl} target="_blank" rel="noreferrer">GitHub ↗</a>
      </nav>
      <a className="nav-cta" href={githubUrl} target="_blank" rel="noreferrer">
        GitHub <span aria-hidden="true">↗</span>
      </a>
    </header>
  );
}
