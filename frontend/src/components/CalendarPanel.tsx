"use client";

import useSWR from "swr";
import { fetcher, REFRESH } from "@/lib/api";
import { fmtDateTime, timeUntil } from "@/lib/format";
import type { CalendarResponse } from "@/lib/types";

export default function CalendarPanel() {
  const { data, error } = useSWR<CalendarResponse>(
    "/api/calendar?hours_back=24&hours_forward=48",
    fetcher,
    { refreshInterval: REFRESH.calendar },
  );

  const now = Date.now() / 1000;

  return (
    <div className="card">
      <div className="card-head">
        <span>Economic Calendar</span>
        <span className="hint">{data ? `source: ${data.source}` : ""}</span>
      </div>
      <div className="card-body flush" style={{ maxHeight: 360, overflowY: "auto" }}>
        {error && <div className="error-note">Calendar unavailable</div>}
        {data && data.events.length === 0 && (
          <div className="center-note">No events in the window</div>
        )}
        {data && data.events.length > 0 && (
          <table className="table">
            <thead>
              <tr>
                <th>Time (local)</th>
                <th>Event</th>
                <th className="num">Actual</th>
                <th className="num">Forecast</th>
                <th className="num">Prev</th>
              </tr>
            </thead>
            <tbody>
              {data.events.map((event, i) => {
                const isPast = event.ts < now;
                return (
                  <tr key={`${event.ts}-${i}`} className={isPast ? "row-past" : ""}>
                    <td className="mono" style={{ whiteSpace: "nowrap" }}>
                      {fmtDateTime(event.ts)}
                      {!isPast && (
                        <span className="muted" style={{ marginLeft: 6 }}>
                          {timeUntil(event.ts)}
                        </span>
                      )}
                    </td>
                    <td>
                      <span className={`impact-dot impact-${event.impact}`} />
                      {event.title}
                      <span className="muted" style={{ marginLeft: 6 }}>
                        {event.country}
                      </span>
                    </td>
                    <td className="num">{event.actual ?? "–"}</td>
                    <td className="num">{event.forecast ?? "–"}</td>
                    <td className="num">{event.previous ?? "–"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
