import Link from "next/link";
import { LatticeMark } from "./LatticeMark";

const githubUrl = "https://github.com/Arin016/context-lattice";

export function SiteHeader({ theme = "dark" }: { theme?: "dark" | "light" }) {
  return (
    <nav className={`site-nav site-nav-${theme}`} aria-label="Primary navigation">
      <Link className="brand" href="/" aria-label="Context Lattice home">
        <LatticeMark />
        <span>Context Lattice</span>
      </Link>
      <div className="nav-links">
        <Link href="/#product">Product</Link>
        <Link href="/engineering">Engineering</Link>
        <Link href="/research">Research</Link>
        <Link href="/security">Security</Link>
        <Link href="/docs">Docs</Link>
      </div>
      <a className="nav-cta" href={githubUrl} target="_blank" rel="noreferrer">
        GitHub <span aria-hidden="true">↗</span>
      </a>
    </nav>
  );
}
