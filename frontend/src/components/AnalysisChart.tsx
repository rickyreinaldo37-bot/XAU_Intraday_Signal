"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import useSWR from "swr";
import type {
  CandlestickData,
  IChartApi,
  ISeriesApi,
  LineData,
  SeriesMarker,
  Time,
} from "lightweight-charts";
import { fetcher, REFRESH } from "@/lib/api";
import type { CandleSeries, TechnicalSummary } from "@/lib/types";

interface ZoneBox {
  key: string;
  top: number; // px
  height: number; // px
  left: number; // px
  width: number; // px
  color: string;
  border: string;
  label: string;
}

const GREEN = "#2fbf71";
const RED = "#e5484d";

/**
 * Our own annotated chart (TradingView's open-source lightweight-charts):
 * candles + EMA20/50 + S/R price lines + BOS/CHoCH markers, with order
 * blocks and fair value gaps drawn as translucent overlay zones.
 */
export default function AnalysisChart({ timeframe }: { timeframe: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const emaFastRef = useRef<ISeriesApi<"Line"> | null>(null);
  const emaSlowRef = useRef<ISeriesApi<"Line"> | null>(null);
  const [zones, setZones] = useState<ZoneBox[]>([]);
  const [ready, setReady] = useState(false);

  const { data: series, error: candlesError } = useSWR<CandleSeries>(
    `/api/market/candles?timeframe=${timeframe}&limit=400`,
    fetcher,
    { refreshInterval: REFRESH.candles },
  );
  const { data: technical } = useSWR<TechnicalSummary>(
    `/api/analysis/technical?timeframe=${timeframe}`,
    fetcher,
    { refreshInterval: REFRESH.technical },
  );

  // Create the chart once.
  useEffect(() => {
    let disposed = false;
    let cleanup: (() => void) | undefined;
    (async () => {
      const { createChart, ColorType, CrosshairMode } = await import("lightweight-charts");
      if (disposed || !containerRef.current) return;
      const chart = createChart(containerRef.current, {
        layout: {
          background: { type: ColorType.Solid, color: "#141926" },
          textColor: "#7d89a3",
          fontSize: 11,
        },
        grid: {
          vertLines: { color: "rgba(35,43,63,0.45)" },
          horzLines: { color: "rgba(35,43,63,0.45)" },
        },
        crosshair: { mode: CrosshairMode.Normal },
        rightPriceScale: { borderColor: "#232b3f" },
        timeScale: { borderColor: "#232b3f", timeVisible: true, secondsVisible: false },
        // Explicit locale: some environments report invalid BCP-47 system
        // locales (e.g. "en-US@posix"), which would break Intl formatting.
        localization: { locale: "en-US" },
        autoSize: true,
      });
      const candleSeries = chart.addCandlestickSeries({
        upColor: GREEN,
        downColor: RED,
        borderUpColor: GREEN,
        borderDownColor: RED,
        wickUpColor: GREEN,
        wickDownColor: RED,
      });
      const emaFast = chart.addLineSeries({
        color: "#d4a437",
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      const emaSlow = chart.addLineSeries({
        color: "#6f7fb3",
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      chartRef.current = chart;
      seriesRef.current = candleSeries;
      emaFastRef.current = emaFast;
      emaSlowRef.current = emaSlow;
      setReady(true);
      cleanup = () => chart.remove();
    })();
    return () => {
      disposed = true;
      cleanup?.();
      chartRef.current = null;
      seriesRef.current = null;
      setReady(false);
    };
  }, []);

  // Push candle data.
  useEffect(() => {
    if (!ready || !seriesRef.current || !series) return;
    const data: CandlestickData[] = series.candles.map((c) => ({
      time: c.ts as Time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));
    seriesRef.current.setData(data);
    chartRef.current?.timeScale().fitContent();
  }, [ready, series]);

  // EMA overlays computed client-side from the candles we already have.
  useEffect(() => {
    if (!ready || !series || !emaFastRef.current || !emaSlowRef.current) return;
    const closes = series.candles.map((c) => c.close);
    const times = series.candles.map((c) => c.ts as Time);
    emaFastRef.current.setData(emaSeries(closes, times, 20));
    emaSlowRef.current.setData(emaSeries(closes, times, 50));
  }, [ready, series]);

  // S/R price lines + structure markers.
  useEffect(() => {
    if (!ready || !seriesRef.current || !technical) return;
    const candleSeries = seriesRef.current;

    const priceLines = technical.levels.map((level) =>
      candleSeries.createPriceLine({
        price: level.price,
        color: level.kind === "resistance" ? "rgba(229,72,77,0.75)" : "rgba(47,191,113,0.75)",
        lineWidth: 1,
        lineStyle: 2, // dashed
        axisLabelVisible: true,
        title: `${level.kind === "resistance" ? "R" : "S"}×${level.touches}`,
      }),
    );

    const markers: SeriesMarker<Time>[] = technical.structure_events.slice(-8).map((event) => ({
      time: event.ts as Time,
      position: event.direction === "bullish" ? "belowBar" : "aboveBar",
      color: event.direction === "bullish" ? GREEN : RED,
      shape: event.direction === "bullish" ? "arrowUp" : "arrowDown",
      text: event.kind,
    }));
    markers.sort((a, b) => Number(a.time) - Number(b.time));
    candleSeries.setMarkers(markers);

    return () => {
      priceLines.forEach((line) => candleSeries.removePriceLine(line));
      candleSeries.setMarkers([]);
    };
  }, [ready, technical]);

  // Order block / FVG overlay zones (absolutely positioned divs).
  const zoneInputs = useMemo(() => {
    if (!technical || !series) return [];
    const lastTs = series.candles.length
      ? series.candles[series.candles.length - 1].ts
      : 0;
    const obs = technical.order_blocks.map((b, i) => ({
      key: `ob-${i}`,
      from: b.ts,
      to: lastTs,
      top: b.top,
      bottom: b.bottom,
      color: b.kind === "bullish" ? "rgba(47,191,113,0.13)" : "rgba(229,72,77,0.13)",
      border: b.kind === "bullish" ? "rgba(47,191,113,0.45)" : "rgba(229,72,77,0.45)",
      label: `${b.kind === "bullish" ? "Bull" : "Bear"} OB${b.mitigated ? " (tested)" : ""}`,
    }));
    const fvgs = technical.fvgs.map((g, i) => ({
      key: `fvg-${i}`,
      from: g.ts,
      to: lastTs,
      top: g.top,
      bottom: g.bottom,
      color: g.kind === "bullish" ? "rgba(212,164,55,0.10)" : "rgba(111,127,179,0.12)",
      border: g.kind === "bullish" ? "rgba(212,164,55,0.4)" : "rgba(111,127,179,0.45)",
      label: `${g.kind === "bullish" ? "Bull" : "Bear"} FVG`,
    }));
    return [...obs, ...fvgs];
  }, [technical, series]);

  useEffect(() => {
    if (!ready || !chartRef.current || !seriesRef.current) return;
    const chart = chartRef.current;
    const candleSeries = seriesRef.current;

    const recompute = () => {
      const container = containerRef.current;
      if (!container) return;
      const width = container.clientWidth;
      const boxes: ZoneBox[] = [];
      for (const zone of zoneInputs) {
        const yTop = candleSeries.priceToCoordinate(zone.top);
        const yBottom = candleSeries.priceToCoordinate(zone.bottom);
        let xFrom = chart.timeScale().timeToCoordinate(zone.from as Time);
        if (yTop == null || yBottom == null) continue;
        if (xFrom == null) xFrom = 0 as never; // zone starts left of the visible range
        const left = Math.max(0, Number(xFrom));
        boxes.push({
          key: zone.key,
          top: Math.min(yTop, yBottom),
          height: Math.max(2, Math.abs(yBottom - yTop)),
          left,
          width: Math.max(0, width - left - 62), // keep clear of the price axis
          color: zone.color,
          border: zone.border,
          label: zone.label,
        });
      }
      setZones(boxes);
    };

    recompute();
    const timeScale = chart.timeScale();
    timeScale.subscribeVisibleTimeRangeChange(recompute);
    const interval = setInterval(recompute, 1000); // covers resize/scale changes
    return () => {
      timeScale.unsubscribeVisibleTimeRangeChange(recompute);
      clearInterval(interval);
    };
  }, [ready, zoneInputs]);

  return (
    <div>
      <div className="chart-wrap">
        <div ref={containerRef} style={{ position: "absolute", inset: 0 }} />
        {zones.map((zone) => (
          <div
            key={zone.key}
            className="chart-overlay-zone"
            style={{
              top: zone.top,
              left: zone.left,
              width: zone.width,
              height: zone.height,
              background: zone.color,
              border: `1px dashed ${zone.border}`,
            }}
            title={zone.label}
          >
            <span
              style={{
                fontSize: 9,
                color: zone.border,
                paddingLeft: 4,
                userSelect: "none",
              }}
            >
              {zone.label}
            </span>
          </div>
        ))}
        {candlesError && (
          <div className="center-note" style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center" }}>
            Price feed unavailable: {String(candlesError.message ?? candlesError)}
          </div>
        )}
      </div>
      <div className="chart-legend">
        <span><span className="swatch" style={{ background: "#d4a437" }} /> EMA20</span>
        <span><span className="swatch" style={{ background: "#6f7fb3" }} /> EMA50</span>
        <span><span className="swatch" style={{ background: "rgba(47,191,113,0.5)" }} /> Support / Bull OB</span>
        <span><span className="swatch" style={{ background: "rgba(229,72,77,0.5)" }} /> Resistance / Bear OB</span>
        <span><span className="swatch" style={{ background: "rgba(212,164,55,0.5)" }} /> FVG</span>
        <span>▲▼ BOS / CHoCH</span>
        {technical && (
          <span className="mono">
            RSI {technical.indicators.rsi ?? "–"} · ATR {technical.indicators.atr ?? "–"}
          </span>
        )}
      </div>
    </div>
  );
}

function emaSeries(closes: number[], times: Time[], period: number): LineData[] {
  const out: LineData[] = [];
  if (closes.length < period) return out;
  const alpha = 2 / (period + 1);
  let prev = closes.slice(0, period).reduce((a, b) => a + b, 0) / period;
  out.push({ time: times[period - 1], value: prev });
  for (let i = period; i < closes.length; i++) {
    prev = closes[i] * alpha + prev * (1 - alpha);
    out.push({ time: times[i], value: prev });
  }
  return out;
}
