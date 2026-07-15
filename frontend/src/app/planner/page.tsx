"use client";

import useSWR from "swr";
import { fetcher, mutateApi } from "@/lib/api";
import { biasColor, fmtPrice } from "@/lib/format";
import type { PlanSuggestion, TradePlan } from "@/lib/types";

export default function PlannerPage() {
  const { data: suggestion, isLoading, mutate: refreshSuggestion } = useSWR<PlanSuggestion>(
    "/api/plans/suggest",
    fetcher,
  );
  const { data: plans, mutate: refreshPlans } = useSWR<TradePlan[]>("/api/plans", fetcher);

  async function savePlan() {
    if (!suggestion || suggestion.stance === "stand_aside") return;
    await mutateApi("/api/plans", "POST", {
      direction: suggestion.stance,
      entry: suggestion.entry,
      stop_loss: suggestion.stop_loss,
      take_profit_1: suggestion.take_profit_1,
      take_profit_2: suggestion.take_profit_2,
      size_lots: suggestion.size_lots,
      risk_amount: suggestion.risk_amount,
      rationale: suggestion.rationale.join("\n"),
      signal_bias: suggestion.bias,
      signal_confidence: suggestion.confidence,
    });
    refreshPlans();
  }

  async function setStatus(plan: TradePlan, status: TradePlan["status"]) {
    await mutateApi(`/api/plans/${plan.id}`, "PATCH", { status });
    refreshPlans();
  }

  async function removePlan(plan: TradePlan) {
    await mutateApi(`/api/plans/${plan.id}`, "DELETE");
    refreshPlans();
  }

  return (
    <>
      <div className="card">
        <div className="card-head">
          <span>Suggested Plan (from current signal)</span>
          <button className="btn ghost small" onClick={() => refreshSuggestion()}>
            Recompute
          </button>
        </div>
        <div className="card-body">
          {isLoading && <div className="center-note">Deriving plan from the live signal…</div>}
          {suggestion && (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
                <span
                  className="gauge-value"
                  style={{ color: biasColor(suggestion.stance), fontSize: 26 }}
                >
                  {suggestion.stance === "stand_aside"
                    ? "STAND ASIDE"
                    : suggestion.stance.toUpperCase()}
                </span>
                <span className={`badge ${suggestion.bias}`}>
                  signal: {suggestion.bias} · {Math.round(suggestion.confidence)}/100
                </span>
                {suggestion.stance !== "stand_aside" && (
                  <button className="btn" onClick={savePlan}>
                    Save plan
                  </button>
                )}
              </div>

              {suggestion.stance !== "stand_aside" && (
                <div className="stat-grid section-gap">
                  <div className="stat">
                    <div className="v">{fmtPrice(suggestion.entry)}</div>
                    <div className="k">Entry</div>
                  </div>
                  <div className="stat">
                    <div className="v" style={{ color: "var(--red)" }}>
                      {fmtPrice(suggestion.stop_loss)}
                    </div>
                    <div className="k">Stop loss</div>
                  </div>
                  <div className="stat">
                    <div className="v" style={{ color: "var(--green)" }}>
                      {fmtPrice(suggestion.take_profit_1)}
                    </div>
                    <div className="k">Take profit 1</div>
                  </div>
                  <div className="stat">
                    <div className="v" style={{ color: "var(--green)" }}>
                      {fmtPrice(suggestion.take_profit_2)}
                    </div>
                    <div className="k">Take profit 2</div>
                  </div>
                  <div className="stat">
                    <div className="v">{suggestion.rr_ratio ?? "–"}</div>
                    <div className="k">R : R (to TP1)</div>
                  </div>
                  <div className="stat">
                    <div className="v">{suggestion.size_lots ?? "–"}</div>
                    <div className="k">Size (lots)</div>
                  </div>
                  <div className="stat">
                    <div className="v">${fmtPrice(suggestion.risk_amount, 0)}</div>
                    <div className="k">Risk amount</div>
                  </div>
                </div>
              )}

              <ul className="evidence section-gap">
                {suggestion.rationale.map((line, i) => (
                  <li key={i}>{line}</li>
                ))}
              </ul>
              <p className="disclaimer">
                Plan skeletons are decision support only - review, adjust and execute (or not) at
                your own discretion. Nothing here is financial advice.
              </p>
            </>
          )}
        </div>
      </div>

      <div className="card section-gap">
        <div className="card-head">Saved Plans</div>
        <div className="card-body flush">
          {!plans || plans.length === 0 ? (
            <div className="center-note">No saved plans yet.</div>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table className="table">
                <thead>
                  <tr>
                    <th>Created</th>
                    <th>Dir</th>
                    <th className="num">Entry</th>
                    <th className="num">SL</th>
                    <th className="num">TP1</th>
                    <th className="num">R:R</th>
                    <th className="num">Lots</th>
                    <th>Status</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {plans.map((plan) => (
                    <tr key={plan.id}>
                      <td className="mono">{plan.created_at.slice(0, 16).replace("T", " ")}</td>
                      <td>
                        <span className={`badge ${plan.direction === "long" ? "bullish" : "bearish"}`}>
                          {plan.direction}
                        </span>
                      </td>
                      <td className="num">{fmtPrice(plan.entry)}</td>
                      <td className="num">{fmtPrice(plan.stop_loss)}</td>
                      <td className="num">{fmtPrice(plan.take_profit_1)}</td>
                      <td className="num">{plan.rr_ratio ?? "–"}</td>
                      <td className="num">{plan.size_lots ?? "–"}</td>
                      <td>
                        <select
                          value={plan.status}
                          onChange={(e) => setStatus(plan, e.target.value as TradePlan["status"])}
                          style={{
                            background: "var(--bg-soft)",
                            color: "var(--text)",
                            border: "1px solid var(--border)",
                            borderRadius: 6,
                            padding: "3px 6px",
                          }}
                        >
                          <option value="planned">planned</option>
                          <option value="active">active</option>
                          <option value="done">done</option>
                          <option value="cancelled">cancelled</option>
                        </select>
                      </td>
                      <td>
                        <button className="btn danger small" onClick={() => removePlan(plan)}>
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
