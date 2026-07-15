"use client";

import { useState } from "react";
import useSWR from "swr";
import { fetcher, mutateApi } from "@/lib/api";
import { fmtPrice, fmtSigned } from "@/lib/format";
import type { JournalEntry, JournalStats } from "@/lib/types";

const EMPTY_FORM = {
  direction: "long",
  entry: "",
  exit: "",
  stop_loss: "",
  size_lots: "",
  setup: "",
  tags: "",
  notes: "",
};

export default function JournalPage() {
  const { data: entries, mutate: refreshEntries } = useSWR<JournalEntry[]>(
    "/api/journal",
    fetcher,
  );
  const { data: stats, mutate: refreshStats } = useSWR<JournalStats>(
    "/api/journal/stats",
    fetcher,
  );
  const [form, setForm] = useState<Record<string, string>>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  function setField(key: string, value: string) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    const entry = parseFloat(form.entry);
    if (Number.isNaN(entry)) {
      setFormError("Entry price is required");
      return;
    }
    setSaving(true);
    try {
      await mutateApi("/api/journal", "POST", {
        direction: form.direction,
        entry,
        exit: form.exit ? parseFloat(form.exit) : null,
        stop_loss: form.stop_loss ? parseFloat(form.stop_loss) : null,
        size_lots: form.size_lots ? parseFloat(form.size_lots) : null,
        setup: form.setup,
        tags: form.tags,
        notes: form.notes,
      });
      setForm(EMPTY_FORM);
      refreshEntries();
      refreshStats();
    } catch (err) {
      setFormError(String((err as Error).message ?? err));
    } finally {
      setSaving(false);
    }
  }

  async function closeTrade(entry: JournalEntry) {
    const exitRaw = window.prompt(`Exit price for #${entry.id} (${entry.direction} @ ${entry.entry})`);
    if (!exitRaw) return;
    const exit = parseFloat(exitRaw);
    if (Number.isNaN(exit)) return;
    await mutateApi(`/api/journal/${entry.id}`, "PATCH", { exit });
    refreshEntries();
    refreshStats();
  }

  async function remove(entry: JournalEntry) {
    await mutateApi(`/api/journal/${entry.id}`, "DELETE");
    refreshEntries();
    refreshStats();
  }

  return (
    <>
      {stats && (
        <div className="stat-grid" style={{ marginBottom: 16 }}>
          <div className="stat">
            <div className="v">{stats.closed_trades}<span className="muted" style={{ fontSize: 12 }}>/{stats.total_trades}</span></div>
            <div className="k">Closed / total trades</div>
          </div>
          <div className="stat">
            <div className="v">{stats.win_rate != null ? `${stats.win_rate}%` : "–"}</div>
            <div className="k">Win rate</div>
          </div>
          <div className="stat">
            <div className="v" style={{ color: stats.total_pnl >= 0 ? "var(--green)" : "var(--red)" }}>
              {fmtSigned(stats.total_pnl, 0)}
            </div>
            <div className="k">Total PnL ($)</div>
          </div>
          <div className="stat">
            <div className="v">{stats.expectancy_r ?? "–"}</div>
            <div className="k">Expectancy (R)</div>
          </div>
          <div className="stat">
            <div className="v">{stats.profit_factor ?? "–"}</div>
            <div className="k">Profit factor</div>
          </div>
          <div className="stat">
            <div className="v">{stats.max_drawdown_r ?? "–"}</div>
            <div className="k">Max drawdown (R)</div>
          </div>
          <div className="stat" style={{ gridColumn: "span 2", minWidth: 200 }}>
            <EquityCurve points={stats.equity_curve_r} />
            <div className="k">Equity curve (cumulative R)</div>
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-head">Log a Trade</div>
        <div className="card-body">
          <form onSubmit={submit}>
            <div className="form-grid">
              <div className="field">
                <label>Direction</label>
                <select value={form.direction} onChange={(e) => setField("direction", e.target.value)}>
                  <option value="long">long</option>
                  <option value="short">short</option>
                </select>
              </div>
              <div className="field">
                <label>Entry *</label>
                <input inputMode="decimal" value={form.entry} onChange={(e) => setField("entry", e.target.value)} placeholder="2412.50" />
              </div>
              <div className="field">
                <label>Exit (blank = still open)</label>
                <input inputMode="decimal" value={form.exit} onChange={(e) => setField("exit", e.target.value)} placeholder="2425.00" />
              </div>
              <div className="field">
                <label>Stop loss</label>
                <input inputMode="decimal" value={form.stop_loss} onChange={(e) => setField("stop_loss", e.target.value)} placeholder="2405.00" />
              </div>
              <div className="field">
                <label>Size (lots)</label>
                <input inputMode="decimal" value={form.size_lots} onChange={(e) => setField("size_lots", e.target.value)} placeholder="0.10" />
              </div>
              <div className="field">
                <label>Setup</label>
                <input value={form.setup} onChange={(e) => setField("setup", e.target.value)} placeholder="OB retest / CPI fade…" />
              </div>
              <div className="field">
                <label>Tags (comma separated)</label>
                <input value={form.tags} onChange={(e) => setField("tags", e.target.value)} placeholder="london, news, a+" />
              </div>
            </div>
            <div className="field section-gap">
              <label>Notes</label>
              <textarea rows={2} value={form.notes} onChange={(e) => setField("notes", e.target.value)} placeholder="What was the thesis? What did you learn?" />
            </div>
            {formError && <div className="error-note" style={{ padding: "6px 0" }}>{formError}</div>}
            <div className="section-gap">
              <button className="btn" disabled={saving} type="submit">
                {saving ? "Saving…" : "Add entry"}
              </button>
            </div>
          </form>
        </div>
      </div>

      <div className="card section-gap">
        <div className="card-head">Trade History</div>
        <div className="card-body flush">
          {!entries || entries.length === 0 ? (
            <div className="center-note">No trades logged yet.</div>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table className="table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Opened</th>
                    <th>Dir</th>
                    <th className="num">Entry</th>
                    <th className="num">Exit</th>
                    <th className="num">Lots</th>
                    <th className="num">PnL $</th>
                    <th className="num">R</th>
                    <th>Setup / notes</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {entries.map((entry) => (
                    <tr key={entry.id}>
                      <td className="mono">{entry.id}</td>
                      <td className="mono">{entry.opened_at.slice(0, 16).replace("T", " ")}</td>
                      <td>
                        <span className={`badge ${entry.direction === "long" ? "bullish" : "bearish"}`}>
                          {entry.direction}
                        </span>
                      </td>
                      <td className="num">{fmtPrice(entry.entry)}</td>
                      <td className="num">{entry.exit != null ? fmtPrice(entry.exit) : <span className="muted">open</span>}</td>
                      <td className="num">{entry.size_lots ?? "–"}</td>
                      <td className="num" style={{ color: (entry.pnl ?? 0) > 0 ? "var(--green)" : (entry.pnl ?? 0) < 0 ? "var(--red)" : undefined }}>
                        {entry.pnl != null ? fmtSigned(entry.pnl, 0) : "–"}
                      </td>
                      <td className="num">{entry.r_multiple != null ? fmtSigned(entry.r_multiple, 2) : "–"}</td>
                      <td style={{ maxWidth: 260 }}>
                        <div>{entry.setup}</div>
                        {entry.tags && <div className="muted" style={{ fontSize: 11 }}>{entry.tags}</div>}
                        {entry.notes && <div className="muted" style={{ fontSize: 11 }}>{entry.notes}</div>}
                      </td>
                      <td style={{ whiteSpace: "nowrap" }}>
                        {entry.exit == null && (
                          <button className="btn ghost small" onClick={() => closeTrade(entry)} style={{ marginRight: 6 }}>
                            Close
                          </button>
                        )}
                        <button className="btn danger small" onClick={() => remove(entry)}>
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </>
  );
}

function EquityCurve({ points }: { points: number[] }) {
  if (points.length < 2) {
    return <div className="muted" style={{ fontSize: 12, padding: "8px 0" }}>Need ≥2 closed trades</div>;
  }
  const width = 220;
  const height = 44;
  const min = Math.min(0, ...points);
  const max = Math.max(0, ...points);
  const span = max - min || 1;
  const coords = points.map((value, i) => {
    const x = (i / (points.length - 1)) * width;
    const y = height - ((value - min) / span) * height;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const last = points[points.length - 1];
  return (
    <svg width={width} height={height} style={{ display: "block" }}>
      <polyline
        fill="none"
        stroke={last >= 0 ? "var(--green)" : "var(--red)"}
        strokeWidth="1.5"
        points={coords.join(" ")}
      />
    </svg>
  );
}
