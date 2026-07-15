"use client";

import { useState } from "react";
import TradingViewChart from "@/components/TradingViewChart";
import AnalysisChart from "@/components/AnalysisChart";

const TIMEFRAMES = ["5m", "15m", "30m", "1h", "4h"];

export default function ChartCard() {
  const [tab, setTab] = useState<"tradingview" | "analysis">("tradingview");
  const [timeframe, setTimeframe] = useState("15m");

  return (
    <div className="card">
      <div className="card-head">
        <div className="chart-tabs">
          <button
            className={tab === "tradingview" ? "active" : ""}
            onClick={() => setTab("tradingview")}
          >
            TradingView (live)
          </button>
          <button
            className={tab === "analysis" ? "active" : ""}
            onClick={() => setTab("analysis")}
          >
            Analysis chart (S/R · OB · FVG)
          </button>
        </div>
        {tab === "analysis" ? (
          <div className="tf-tabs">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                className={tf === timeframe ? "active" : ""}
                onClick={() => setTimeframe(tf)}
              >
                {tf}
              </button>
            ))}
          </div>
        ) : (
          <span className="hint">OANDA:XAUUSD · streams in your browser</span>
        )}
      </div>
      <div className="card-body flush">
        {tab === "tradingview" ? (
          <div className="chart-wrap">
            <TradingViewChart />
          </div>
        ) : (
          <AnalysisChart timeframe={timeframe} />
        )}
      </div>
    </div>
  );
}
