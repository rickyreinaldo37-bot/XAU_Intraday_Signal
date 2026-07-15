"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import useSWR from "swr";
import { fetcher, REFRESH } from "@/lib/api";
import { fmtPrice, fmtSigned, timeAgo } from "@/lib/format";
import type { PriceQuote, SignalResult } from "@/lib/types";

const LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/outlook", label: "Outlook" },
  { href: "/planner", label: "Planner" },
  { href: "/journal", label: "Journal" },
  { href: "/settings", label: "Settings" },
];

export default function TopBar() {
  const pathname = usePathname();
  const { data: quote } = useSWR<PriceQuote>("/api/market/price", fetcher, {
    refreshInterval: REFRESH.price,
  });
  const { data: signal } = useSWR<SignalResult>("/api/signal", fetcher, {
    refreshInterval: REFRESH.signal,
  });

  const changeColor =
    quote?.change != null
      ? quote.change >= 0
        ? "var(--green)"
        : "var(--red)"
      : "var(--muted)";

  return (
    <header className="topbar">
      <div className="brand">
        <span>
          <span className="gold">GOLD</span> AI TERMINAL
        </span>
        <span className="sub">XAU/USD decision support</span>
      </div>
      <nav className="nav">
        {LINKS.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className={pathname === link.href ? "active" : ""}
          >
            {link.label}
          </Link>
        ))}
      </nav>
      <div className="ticker">
        {signal && (
          <span className={`badge ${signal.bias}`}>
            {signal.bias.toUpperCase()} · {Math.round(signal.confidence)}
          </span>
        )}
        <div>
          <div className="price" style={{ color: changeColor }}>
            {fmtPrice(quote?.price)}
          </div>
        </div>
        <div className="meta">
          <div>
            {fmtSigned(quote?.change)} (
            {quote?.change_percent != null
              ? `${fmtSigned(quote.change_percent, 2)}%`
              : "–"}
            )
          </div>
          <div>
            {quote ? `${quote.symbol} · ${quote.source} · ${timeAgo(quote.ts)}` : "connecting…"}
          </div>
        </div>
      </div>
    </header>
  );
}
