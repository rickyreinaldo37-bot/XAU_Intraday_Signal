"use client";

import useSWR from "swr";
import { fetcher, REFRESH } from "@/lib/api";
import type { FedWatchOutlook } from "@/lib/types";

function moveLabel(bps: string): string {
  const n = parseInt(bps, 10);
  if (Number.isNaN(n)) return bps;
  if (n === 0) return "Hold";
  return `${n < 0 ? "Cut" : "Hike"} ${Math.abs(n)}bp`;
}

export default function FedWatchPanel() {
  const { data, error } = useSWR<FedWatchOutlook>("/api/fedwatch", fetcher, {
    refreshInterval: REFRESH.fedwatch,
  });

  return (
    <div className="card">
      <div className="card-head">
        <span>FedWatch · Rate Expectations</span>
        <span className="hint">{data ? `source: ${data.source}` : ""}</span>
      </div>
      <div className="card-body">
        {error && <div className="error-note">Rate probability data unavailable</div>}
        {data && (
          <>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
              <div>
                <div className="mono" style={{ fontSize: 16, fontWeight: 700 }}>
                  {data.meeting_date}
                </div>
                <div className="muted" style={{ fontSize: 11 }}>
                  next FOMC decision · {data.days_to_meeting}d away
                </div>
              </div>
              <div style={{ textAlign: "right" }}>
                <div className="mono" style={{ fontSize: 16, fontWeight: 700, color: data.expected_move_bps < 0 ? "var(--green)" : data.expected_move_bps > 0 ? "var(--red)" : "var(--muted)" }}>
                  {data.expected_move_bps > 0 ? "+" : ""}
                  {data.expected_move_bps} bps
                </div>
                <div className="muted" style={{ fontSize: 11 }}>
                  expected move · target {data.current_target_range}
                </div>
              </div>
            </div>

            <div className="section-gap">
              {Object.entries(data.probabilities)
                .sort(([a], [b]) => parseInt(a, 10) - parseInt(b, 10))
                .map(([bps, probability]) => (
                  <div className="prob-row" key={bps}>
                    <span className="prob-label">{moveLabel(bps)}</span>
                    <div className="prob-track">
                      <div className="prob-fill" style={{ width: `${probability * 100}%` }} />
                    </div>
                    <span className="prob-pct">{Math.round(probability * 100)}%</span>
                  </div>
                ))}
            </div>

            {data.note && <p className="disclaimer">{data.note}</p>}
          </>
        )}
      </div>
    </div>
  );
}
