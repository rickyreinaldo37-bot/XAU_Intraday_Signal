export function fmtPrice(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  return value.toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function fmtSigned(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  const sign = value > 0 ? "+" : "";
  return `${sign}${fmtPrice(value, digits)}`;
}

export function fmtTime(tsSeconds: number): string {
  return new Date(tsSeconds * 1000).toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function fmtDateTime(tsSeconds: number): string {
  return new Date(tsSeconds * 1000).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function timeAgo(tsSeconds: number): string {
  const diff = Math.max(0, Date.now() / 1000 - tsSeconds);
  if (diff < 90) return `${Math.round(diff)}s ago`;
  if (diff < 5400) return `${Math.round(diff / 60)}m ago`;
  if (diff < 172800) return `${Math.round(diff / 3600)}h ago`;
  return `${Math.round(diff / 86400)}d ago`;
}

export function timeUntil(tsSeconds: number): string {
  const diff = tsSeconds - Date.now() / 1000;
  if (diff <= 0) return "now";
  if (diff < 5400) return `in ${Math.round(diff / 60)}m`;
  if (diff < 172800) return `in ${Math.round(diff / 3600)}h`;
  return `in ${Math.round(diff / 86400)}d`;
}

export function biasColor(bias: string): string {
  if (bias === "bullish" || bias === "long") return "var(--green)";
  if (bias === "bearish" || bias === "short") return "var(--red)";
  return "var(--muted)";
}
