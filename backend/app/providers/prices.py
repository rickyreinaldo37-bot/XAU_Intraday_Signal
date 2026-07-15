"""Price feed providers for XAU/USD.

- YahooPriceProvider    : no API key; GC=F (COMEX gold futures) or XAUUSD=X
- TwelveDataPriceProvider: real spot XAU/USD, free API key tier
- SyntheticPriceProvider : deterministic offline data for demos/development

Note: the TradingView chart on the dashboard streams its own real-time data
directly in the browser; these providers feed the analysis engine.
"""
from __future__ import annotations

import math
import random
import time

import httpx

from app.providers.base import PriceProvider, ProviderError
from app.schemas.market import Candle, PriceQuote

_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) GoldAITerminal/1.0"}

# timeframe -> (yahoo interval, yahoo range)
_YAHOO_TF = {
    "1m": ("1m", "1d"),
    "5m": ("5m", "5d"),
    "15m": ("15m", "5d"),
    "30m": ("30m", "1mo"),
    "1h": ("60m", "1mo"),
    "4h": ("60m", "3mo"),  # aggregated client-side
    "1d": ("1d", "1y"),
}

_TWELVE_TF = {"1m": "1min", "5m": "5min", "15m": "15min", "30m": "30min", "1h": "1h", "1d": "1day"}


class YahooPriceProvider(PriceProvider):
    name = "yahoo"

    def __init__(self, client: httpx.AsyncClient, symbol: str = "GC=F") -> None:
        self._client = client
        self._symbol = symbol

    async def get_quote(self) -> PriceQuote:
        candles = await self.get_candles("1m", limit=30)
        if not candles:
            raise ProviderError("yahoo returned no intraday data")
        last = candles[-1]
        first = candles[0]
        change = last.close - first.close
        return PriceQuote(
            price=last.close,
            change=round(change, 2),
            change_percent=round(change / first.close * 100.0, 3) if first.close else None,
            ts=last.ts,
            symbol=self._symbol,
            source=self.name,
        )

    async def get_candles(self, timeframe: str, limit: int = 400) -> list[Candle]:
        if timeframe not in _YAHOO_TF:
            raise ProviderError(f"unsupported timeframe {timeframe}")
        interval, yrange = _YAHOO_TF[timeframe]
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{self._symbol}"
        resp = await self._client.get(
            url, params={"interval": interval, "range": yrange}, headers=_UA, timeout=15
        )
        resp.raise_for_status()
        payload = resp.json()
        candles = parse_yahoo_chart(payload)
        if timeframe == "4h":
            candles = aggregate_candles(candles, 4 * 3600)
        return candles[-limit:]


def parse_yahoo_chart(payload: dict) -> list[Candle]:
    try:
        result = payload["chart"]["result"][0]
        timestamps = result.get("timestamp") or []
        quote = result["indicators"]["quote"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise ProviderError(f"unexpected yahoo payload: {exc}") from exc
    opens, highs = quote.get("open") or [], quote.get("high") or []
    lows, closes = quote.get("low") or [], quote.get("close") or []
    volumes = quote.get("volume") or []
    candles: list[Candle] = []
    for i, ts in enumerate(timestamps):
        try:
            o, h, l, c = opens[i], highs[i], lows[i], closes[i]
        except IndexError:
            continue
        if None in (ts, o, h, l, c):
            continue  # Yahoo pads incomplete bars with nulls
        v = volumes[i] if i < len(volumes) and volumes[i] is not None else 0.0
        candles.append(Candle(ts=int(ts), open=o, high=h, low=l, close=c, volume=float(v)))
    return candles


def aggregate_candles(candles: list[Candle], bucket_seconds: int) -> list[Candle]:
    if not candles:
        return []
    out: list[Candle] = []
    bucket_ts = None
    o = h = l = c = 0.0
    v = 0.0
    for candle in candles:
        b = candle.ts - candle.ts % bucket_seconds
        if bucket_ts is None or b != bucket_ts:
            if bucket_ts is not None:
                out.append(Candle(ts=bucket_ts, open=o, high=h, low=l, close=c, volume=v))
            bucket_ts, o, h, l, c, v = b, candle.open, candle.high, candle.low, candle.close, candle.volume
        else:
            h = max(h, candle.high)
            l = min(l, candle.low)
            c = candle.close
            v += candle.volume
    if bucket_ts is not None:
        out.append(Candle(ts=bucket_ts, open=o, high=h, low=l, close=c, volume=v))
    return out


class TwelveDataPriceProvider(PriceProvider):
    name = "twelvedata"

    def __init__(self, client: httpx.AsyncClient, api_key: str, symbol: str = "XAU/USD") -> None:
        if not api_key:
            raise ProviderError("TWELVEDATA_API_KEY is required for the twelvedata provider")
        self._client = client
        self._key = api_key
        self._symbol = symbol

    async def get_quote(self) -> PriceQuote:
        resp = await self._client.get(
            "https://api.twelvedata.com/quote",
            params={"symbol": self._symbol, "apikey": self._key},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        if "close" not in data:
            raise ProviderError(f"twelvedata error: {data.get('message', 'unknown')}")
        return PriceQuote(
            price=float(data["close"]),
            change=float(data.get("change", 0) or 0),
            change_percent=float(data.get("percent_change", 0) or 0),
            ts=int(data.get("timestamp") or time.time()),
            symbol=self._symbol,
            source=self.name,
        )

    async def get_candles(self, timeframe: str, limit: int = 400) -> list[Candle]:
        interval = _TWELVE_TF.get(timeframe)
        if interval is None:
            raise ProviderError(f"unsupported timeframe {timeframe}")
        resp = await self._client.get(
            "https://api.twelvedata.com/time_series",
            params={
                "symbol": self._symbol,
                "interval": interval,
                "outputsize": min(limit, 5000),
                "apikey": self._key,
                "timezone": "UTC",
            },
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        values = data.get("values")
        if not values:
            raise ProviderError(f"twelvedata error: {data.get('message', 'no values')}")
        candles: list[Candle] = []
        for row in reversed(values):  # API returns newest first
            from datetime import datetime, timezone

            dt = datetime.fromisoformat(row["datetime"]).replace(tzinfo=timezone.utc)
            candles.append(
                Candle(
                    ts=int(dt.timestamp()),
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row.get("volume", 0) or 0),
                )
            )
        return candles[-limit:]


class SyntheticPriceProvider(PriceProvider):
    """Deterministic random-walk gold series so the whole app runs offline."""

    name = "synthetic"

    def __init__(self, base_price: float = 2650.0, seed: int = 42) -> None:
        self._base = base_price
        self._seed = seed

    async def get_quote(self) -> PriceQuote:
        candles = await self.get_candles("1m", limit=2)
        last = candles[-1]
        prev = candles[0]
        return PriceQuote(
            price=last.close,
            change=round(last.close - prev.close, 2),
            change_percent=round((last.close - prev.close) / prev.close * 100.0, 3),
            ts=last.ts,
            symbol="XAUUSD (synthetic)",
            source=self.name,
        )

    async def get_candles(self, timeframe: str, limit: int = 400) -> list[Candle]:
        seconds = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}
        step = seconds.get(timeframe, 900)
        now = int(time.time())
        end = now - now % step
        rng = random.Random(self._seed)
        candles: list[Candle] = []
        price = self._base
        # Generate a fixed long history so every call is stable per bucket.
        total = limit + 50
        start = end - step * total
        for k in range(total):
            ts = start + k * step
            drift = math.sin(k / 40.0) * 0.4  # slow regime waves
            shock = rng.gauss(0, 1) * 2.2
            o = price
            c = max(1.0, price + drift + shock)
            hi = max(o, c) + abs(rng.gauss(0, 0.8))
            lo = min(o, c) - abs(rng.gauss(0, 0.8))
            candles.append(
                Candle(ts=ts, open=round(o, 2), high=round(hi, 2), low=round(lo, 2),
                       close=round(c, 2), volume=round(abs(rng.gauss(1000, 300)), 0))
            )
            price = c
        return candles[-limit:]
