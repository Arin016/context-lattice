import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Context Lattice — Source-verifiable memory for AI",
  description:
    "An open-source, append-only conversation memory layer with hybrid retrieval, temporal corrections, and verifiable evidence through MCP.",
  openGraph: {
    title: "Context Lattice — Context that lasts. Evidence that holds.",
    description: "Source-verifiable memory infrastructure for AI agents.",
    type: "website",
    images: [
      {
        url: "https://raw.githubusercontent.com/Arin016/context-lattice/main/website/public/og.png",
        width: 1792,
        height: 941,
        alt: "Context Lattice — Context that lasts. Evidence that holds.",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Context Lattice — Context that lasts. Evidence that holds.",
    description: "Source-verifiable memory infrastructure for AI agents.",
    images: [
      "https://raw.githubusercontent.com/Arin016/context-lattice/main/website/public/og.png",
    ],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
