"""FastAPI dependency accessors for app-level singletons."""
from __future__ import annotations

from fastapi import Request

from app.db.base import Database
from app.services.market import MarketService
from app.services.signal import SignalService


def get_signal_service(request: Request) -> SignalService:
    return request.app.state.signal_service


def get_market_service(request: Request) -> MarketService:
    return request.app.state.market_service


def get_db(request: Request) -> Database:
    return request.app.state.db
