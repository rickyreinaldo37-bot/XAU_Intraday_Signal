"use client";

import { useMemo, useState } from "react";
import useSWR from "swr";
import { fetcher, mutateApi } from "@/lib/api";
import { markdownToHtml } from "@/lib/markdown";
import type { DailyOutlook, OutlookStatus, OutlookSummary } from "@/lib/types";

function fmtUtc(iso: string): string {
  try {
    return new Date(iso).toISOString().slice(0, 16).replace("T", " ") + " UTC";
  } catch {
    return iso;
  }
}

export default function OutlookPage() {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [generating, setGenerating] = useState(false);
  const [deliver, setDeliver] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { data: latest, mutate: refreshLatest } = useSWR<DailyOutlook | null>(
    "/api/outlook/latest",
    fetcher,
  );
  const { data: history, mutate: refreshHistory } = useSWR<OutlookSummary[]>(
    "/api/outlook/history?limit=30",
    fetcher,
  );
  const { data: status, mutate: refreshStatus } = useSWR<OutlookStatus>(
    "/api/outlook/status",
    fetcher,
  );
  const { data: selected } = useSWR<DailyOutlook | null>(
    selectedId != null ? `/api/outlook/${selectedId}` : null,
    fetcher,
  );

  const outlook = selectedId != null ? selected : latest;
  const html = useMemo(
    () => (outlook ? markdownToHtml(outlook.markdown) : ""),
    [outlook],
  );

  async function generateNow() {
    setGenerating(true);
    setError(null);
    try {
      await mutateApi<DailyOutlook>("/api/outlook/generate", "POST", { deliver });
      setSelectedId(null);
      refreshLatest();
      refreshHistory();
      refreshStatus();
    } catch (err) {
      setError(String((err as Error).message ?? err));
    } finally {
      setGenerating(false);
    }
  }

  const bias = outlook?.evidence?.signal?.bias;

  return (
    <div className="outlook-grid">
      <section className="card report-card">
        <div className="card-head">
          <span>
            Daily Research Note
            {outlook && (
              <span className={`badge ${bias ?? "neutral"}`} style={{ marginLeft: 10 }}>
                {(bias ?? "n/a").toUpperCase()}
              </span>
            )}
          </span>
          <span className="hint">
            {outlook
              ? `${fmtUtc(outlook.generated_at)} · writer: ${outlook.writer_source} · trigger: ${outlook.trigger}`
              : ""}
          </span>
        </div>
        <div className="card-body">
          {outlook ? (
            <article className="report" dangerouslySetInnerHTML={{ __html: html }} />
          ) : (
            <p className="muted">
              No outlook generated yet. Use “Generate now”, wait for the daily schedule, or run
              <code> python -m app.outlook_cli</code>.
            </p>
          )}
        </div>
      </section>

      <aside className="outlook-side">
        <div className="card">
          <div className="card-head">
            <span>Agent</span>
            <span className="hint">
              {status?.scheduler_enabled ? "scheduler on" : "scheduler off"}
            </span>
          </div>
          <div className="card-body">
            <div className="status-line">
              <span className="muted">Next scheduled run</span>
              <span>{status?.next_run_utc ? fmtUtc(status.next_run_utc) : "—"}</span>
            </div>
            <div className="status-line">
              <span className="muted">Publication time</span>
              <span>
                {status
                  ? `${String(status.hour_utc).padStart(2, "0")}:${String(status.minute_utc).padStart(2, "0")} UTC${status.weekdays_only ? " · Mon–Fri" : ""}`
                  : "—"}
              </span>
            </div>
            <div className="status-line">
              <span className="muted">Delivery channels</span>
              <span>{status?.channels.length ? status.channels.join(", ") : "none configured"}</span>
            </div>
            {outlook?.deliveries?.length ? (
              <div className="status-line">
                <span className="muted">Last delivery</span>
                <span>
                  {outlook.deliveries.map((d) => `${d.channel}: ${d.ok ? "ok" : "failed"}`).join(" · ")}
                </span>
              </div>
            ) : null}
            <label className="deliver-toggle">
              <input
                type="checkbox"
                checked={deliver}
                onChange={(e) => setDeliver(e.target.checked)}
              />
              <span>Deliver to client channels</span>
            </label>
            <button className="btn" onClick={generateNow} disabled={generating}>
              {generating ? "Generating… (can take a minute)" : "Generate now"}
            </button>
            {error && <div className="error-note">{error}</div>}
          </div>
        </div>

        <div className="card">
          <div className="card-head">
            <span>Archive</span>
            <span className="hint">{history?.length ?? 0} reports</span>
          </div>
          <div className="card-body flush">
            <ul className="outlook-history">
              {(history ?? []).map((h) => (
                <li key={h.id}>
                  <button
                    className={
                      (selectedId == null && latest?.id === h.id) || selectedId === h.id
                        ? "active"
                        : ""
                    }
                    onClick={() => setSelectedId(h.id === latest?.id ? null : h.id)}
                  >
                    <span>{h.date}</span>
                    <span className="muted">
                      {h.writer_source} · {h.trigger}
                    </span>
                  </button>
                </li>
              ))}
              {!history?.length && <li className="muted empty">No reports yet</li>}
            </ul>
          </div>
        </div>
      </aside>
    </div>
  );
}
