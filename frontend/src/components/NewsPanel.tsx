"use client";

import useSWR from "swr";
import { fetcher, REFRESH } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import type { NewsResponse } from "@/lib/types";

export default function NewsPanel() {
  const { data, error } = useSWR<NewsResponse>("/api/news?limit=25", fetcher, {
    refreshInterval: REFRESH.news,
  });

  const riskColor =
    data == null
      ? "var(--muted)"
      : data.risk_index >= 50
        ? "var(--red)"
        : data.risk_index >= 20
          ? "var(--amber)"
          : "var(--green)";

  return (
    <div className="card">
      <div className="card-head">
        <span>Geopolitical News</span>
        <span className="hint">
          {data ? (
            <>
              risk index{" "}
              <span className="mono" style={{ color: riskColor, fontWeight: 700 }}>
                {Math.round(data.risk_index)}/100
              </span>{" "}
              · {data.source}
            </>
          ) : (
            ""
          )}
        </span>
      </div>
      <div className="card-body flush" style={{ maxHeight: 360, overflowY: "auto" }}>
        {error && <div className="error-note">News feed unavailable</div>}
        {data && data.items.length === 0 && (
          <div className="center-note">
            No headlines available. Check NEWS_FEEDS configuration / network access.
          </div>
        )}
        {data?.items.map((item, i) => (
          <div className="news-item" key={`${item.ts}-${i}`}>
            <div className="news-title">
              {item.url ? (
                <a href={item.url} target="_blank" rel="noreferrer">
                  {item.title}
                </a>
              ) : (
                item.title
              )}
            </div>
            <div className="news-meta">
              <span>{item.source || "unknown"}</span>
              <span>{timeAgo(item.ts)}</span>
              {item.risk_score !== 0 && (
                <span className="kw">
                  {item.risk_score > 0 ? "risk+" : "risk−"} [{item.matched_keywords.join(", ")}]
                </span>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
