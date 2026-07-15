"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import { fetcher, mutateApi } from "@/lib/api";
import type { ProviderInfo, UserSettings } from "@/lib/types";

const WEIGHT_FIELDS: { key: keyof UserSettings; label: string }[] = [
  { key: "weight_technical", label: "Technicals" },
  { key: "weight_fed", label: "Fed expectations" },
  { key: "weight_macro", label: "Macro data" },
  { key: "weight_news", label: "Geopolitical news" },
];

export default function SettingsPage() {
  const { data: saved, mutate } = useSWR<UserSettings>("/api/settings", fetcher);
  const { data: providers } = useSWR<ProviderInfo>("/api/settings/providers", fetcher);
  const [form, setForm] = useState<UserSettings | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    if (saved && form === null) setForm(saved);
  }, [saved, form]);

  if (!form) {
    return <div className="center-note">Loading settings…</div>;
  }

  const weightSum =
    form.weight_technical + form.weight_fed + form.weight_macro + form.weight_news;

  function setNum(key: keyof UserSettings, raw: string) {
    const value = parseFloat(raw);
    setForm((f) => (f ? { ...f, [key]: Number.isNaN(value) ? 0 : value } : f));
  }

  async function save() {
    if (!form) return;
    setStatus(null);
    try {
      await mutateApi("/api/settings", "PUT", form);
      setStatus("Saved. The signal will use the new weights on its next refresh.");
      mutate(form, { revalidate: true });
    } catch (err) {
      setStatus(`Save failed: ${String((err as Error).message ?? err)}`);
    }
  }

  return (
    <div style={{ maxWidth: 860 }}>
      <div className="card">
        <div className="card-head">
          <span>Signal Weights</span>
          <span className="hint">
            sum {weightSum.toFixed(2)} {Math.abs(weightSum - 1) > 0.001 ? "(will be normalised)" : ""}
          </span>
        </div>
        <div className="card-body">
          {WEIGHT_FIELDS.map(({ key, label }) => (
            <div key={key} style={{ display: "flex", alignItems: "center", gap: 12, margin: "10px 0" }}>
              <span style={{ width: 160, fontSize: 13 }}>{label}</span>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={form[key] as number}
                onChange={(e) => setNum(key, e.target.value)}
                style={{ flex: 1, accentColor: "var(--accent)" }}
              />
              <span className="mono" style={{ width: 44, textAlign: "right" }}>
                {(form[key] as number).toFixed(2)}
              </span>
            </div>
          ))}
          <p className="disclaimer">
            Weights control how much each pillar contributes to the fused bias. Pillars with no
            data are automatically excluded and dampen confidence instead.
          </p>
        </div>
      </div>

      <div className="card section-gap">
        <div className="card-head">Risk &amp; Planning</div>
        <div className="card-body">
          <div className="form-grid">
            <div className="field">
              <label>Account size ($)</label>
              <input
                inputMode="decimal"
                value={form.account_size}
                onChange={(e) => setNum("account_size", e.target.value)}
              />
            </div>
            <div className="field">
              <label>Risk per trade (%)</label>
              <input
                inputMode="decimal"
                value={form.risk_percent}
                onChange={(e) => setNum("risk_percent", e.target.value)}
              />
            </div>
            <div className="field">
              <label>Confidence threshold (plan trigger)</label>
              <input
                inputMode="decimal"
                value={form.confidence_threshold}
                onChange={(e) => setNum("confidence_threshold", e.target.value)}
              />
            </div>
            <div className="field">
              <label>Default timeframe</label>
              <select
                value={form.default_timeframe}
                onChange={(e) =>
                  setForm((f) => (f ? { ...f, default_timeframe: e.target.value } : f))
                }
              >
                {["5m", "15m", "30m", "1h"].map((tf) => (
                  <option key={tf} value={tf}>
                    {tf}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="section-gap">
            <button className="btn" onClick={save}>
              Save settings
            </button>
            {status && (
              <span className="muted" style={{ marginLeft: 12, fontSize: 12 }}>
                {status}
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="card section-gap">
        <div className="card-head">
          <span>Data Providers</span>
          <span className="hint">configured via environment variables (.env)</span>
        </div>
        <div className="card-body flush">
          {providers ? (
            <table className="table">
              <tbody>
                <tr><td>Price feed</td><td className="mono">{providers.price_provider} ({providers.symbol})</td></tr>
                <tr><td>Economic calendar</td><td className="mono">{providers.calendar_provider} (fallback chain)</td></tr>
                <tr><td>Rate probabilities</td><td className="mono">{providers.fedwatch_provider}</td></tr>
                <tr><td>News</td><td className="mono">{providers.news_provider}</td></tr>
                <tr>
                  <td>AI narration</td>
                  <td className="mono">
                    {providers.llm_provider}
                    {providers.llm_provider === "anthropic" &&
                      (providers.llm_configured ? " (key configured)" : " (no API key - using template narration)")}
                  </td>
                </tr>
              </tbody>
            </table>
          ) : (
            <div className="center-note">Loading provider info…</div>
          )}
        </div>
      </div>
    </div>
  );
}
