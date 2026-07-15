"use client";

import useSWR from "swr";
import { fetcher, REFRESH } from "@/lib/api";
import { biasColor, fmtSigned, timeAgo } from "@/lib/format";
import type { SignalResult } from "@/lib/types";

const PILLAR_LABELS: Record<string, string> = {
  technical: "Technicals",
  fed: "Fed expectations",
  macro: "Macro data",
  news: "Geopolitical news",
};

export default function SignalPanel() {
  const { data: signal, error } = useSWR<SignalResult>("/api/signal", fetcher, {
    refreshInterval: REFRESH.signal,
  });

  if (error) {
    return (
      <div className="card">
        <div className="card-head">AI Signal</div>
        <div className="error-note">Signal unavailable: {String(error.message ?? error)}</div>
      </div>
    );
  }
  if (!signal) {
    return (
      <div className="card">
        <div className="card-head">AI Signal</div>
        <div className="center-note">Computing signal…</div>
      </div>
    );
  }

  const color = biasColor(signal.bias);

  return (
    <div className="card">
      <div className="card-head">
        <span>AI Signal</span>
        <span className="hint">
          {signal.narrative_source === "llm" ? "Claude narration" : "rule-based narration"} ·{" "}
          {timeAgo(signal.ts)}
        </span>
      </div>
      <div className="card-body">
        {signal.warnings.map((warning) => (
          <div key={warning} className="warning-banner">
            ⚠ {warning}
          </div>
        ))}

        <div className="gauge-row">
          <div>
            <div className="gauge-value" style={{ color }}>
              {signal.bias.toUpperCase()}
            </div>
            <div className="gauge-label">
              composite score {fmtSigned(signal.overall_score, 0)} / ±100
            </div>
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
              <span className="muted">Confidence</span>
              <span className="mono" style={{ fontWeight: 700 }}>
                {Math.round(signal.confidence)}/100
              </span>
            </div>
            <div className="confidence-track">
              <div
                className="confidence-fill"
                style={{ width: `${signal.confidence}%`, background: color }}
              />
            </div>
          </div>
        </div>

        <div className="section-gap">
          {signal.pillars.map((pillar) => {
            const half = Math.min(50, Math.abs(pillar.score) / 2);
            const positive = pillar.score >= 0;
            return (
              <details key={pillar.name} className="pillar-details">
                <summary>
                  <div className="pillar">
                    <div className="pillar-head">
                      <span>
                        {PILLAR_LABELS[pillar.name]}{" "}
                        <span className="muted">
                          w{pillar.weight.toFixed(2)}
                          {pillar.coverage < 1 ? ` · data ${Math.round(pillar.coverage * 100)}%` : ""}
                        </span>
                      </span>
                      <span
                        className="score"
                        style={{ color: pillar.score === 0 ? "var(--muted)" : positive ? "var(--green)" : "var(--red)" }}
                      >
                        {fmtSigned(pillar.score, 0)}
                      </span>
                    </div>
                    <div className="pillar-track">
                      <div className="pillar-zero" />
                      <div
                        className="pillar-fill"
                        style={{
                          left: positive ? "50%" : `${50 - half}%`,
                          width: `${half}%`,
                          background: positive ? "var(--green)" : "var(--red)",
                        }}
                      />
                    </div>
                  </div>
                </summary>
                <ul className="evidence">
                  {pillar.evidence.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              </details>
            );
          })}
        </div>

        <div className="section-gap">
          <div className="card-head" style={{ border: "none", padding: "0 0 6px 0" }}>
            Trader brief
          </div>
          <p className="narrative">{signal.narrative}</p>
        </div>

        <p className="disclaimer">{signal.disclaimer}</p>
      </div>
    </div>
  );
}
