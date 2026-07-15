from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.routers.deps import get_market_service
from app.schemas.market import CandleSeries, PriceQuote
from app.services.market import MarketService

router = APIRouter(prefix="/api/market", tags=["market"])

_ALLOWED_TF = {"1m", "5m", "15m", "30m", "1h", "4h", "1d"}


@router.get("/price", response_model=PriceQuote)
async def get_price(market: MarketService = Depends(get_market_service)) -> PriceQuote:
    try:
        return await market.get_quote()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"price feed unavailable: {exc}") from exc


@router.get("/candles", response_model=CandleSeries)
async def get_candles(
    timeframe: str = Query("15m"),
    limit: int = Query(400, ge=60, le=1000),
    market: MarketService = Depends(get_market_service),
) -> CandleSeries:
    if timeframe not in _ALLOWED_TF:
        raise HTTPException(status_code=400, detail=f"timeframe must be one of {sorted(_ALLOWED_TF)}")
    try:
        return await market.get_candles(timeframe, limit)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"price feed unavailable: {exc}") from exc
