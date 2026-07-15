"use client";

import { useEffect, useRef } from "react";

declare global {
  interface Window {
    TradingView?: {
      widget: new (config: Record<string, unknown>) => unknown;
    };
  }
}

let tvScriptPromise: Promise<void> | null = null;

function loadTradingViewScript(): Promise<void> {
  if (typeof window === "undefined") return Promise.resolve();
  if (window.TradingView) return Promise.resolve();
  if (!tvScriptPromise) {
    tvScriptPromise = new Promise<void>((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "https://s3.tradingview.com/tv.js";
      script.async = true;
      script.onload = () => resolve();
      script.onerror = () => {
        tvScriptPromise = null;
        reject(new Error("Failed to load TradingView script"));
      };
      document.head.appendChild(script);
    });
  }
  return tvScriptPromise;
}

/**
 * Real-time TradingView chart (free Advanced Chart widget, OANDA:XAUUSD).
 * Streams its own live data in the browser - independent from the backend
 * feed that powers the analysis engine.
 */
export default function TradingViewChart({ symbol = "OANDA:XAUUSD" }: { symbol?: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const containerId = "tv-chart-container";

  useEffect(() => {
    let cancelled = false;
    loadTradingViewScript()
      .then(() => {
        if (cancelled || !window.TradingView || !containerRef.current) return;
        containerRef.current.innerHTML = "";
        new window.TradingView.widget({
          container_id: containerId,
          symbol,
          interval: "15",
          timezone: "Etc/UTC",
          theme: "dark",
          style: "1",
          locale: "en",
          autosize: true,
          hide_side_toolbar: false,
          allow_symbol_change: false,
          studies: ["MAExp@tv-basicstudies", "RSI@tv-basicstudies"],
          backgroundColor: "#141926",
          gridColor: "rgba(35,43,63,0.5)",
        });
      })
      .catch(() => {
        if (containerRef.current) {
          containerRef.current.innerHTML =
            '<div class="center-note">TradingView widget failed to load (no internet access?).<br/>Use the Analysis chart tab instead.</div>';
        }
      });
    return () => {
      cancelled = true;
    };
  }, [symbol]);

  return <div id={containerId} ref={containerRef} style={{ width: "100%", height: "100%" }} />;
}
