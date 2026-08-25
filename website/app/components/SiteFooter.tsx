import Link from "next/link";
import { LatticeMark } from "./LatticeMark";

export function SiteFooter({ theme = "dark" }: { theme?: "dark" | "light" }) {
  return (
    <footer className={`global-footer global-footer-${theme}`}>
      <div className="footer-brand"><LatticeMark /><span>Context Lattice</span></div>
      <div className="footer-links"><Link href="/engineering">Engineering</Link><Link href="/research">Research</Link><Link href="/security">Security</Link><Link href="/docs">Documentation</Link></div>
      <div className="footer-meta"><span>Open source under MIT</span><span>© 2026 Context Lattice</span></div>
    </footer>
  );
}
