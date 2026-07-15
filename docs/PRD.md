# Product Requirements Document (PRD)Gold AI Terminal
PurposeThis PRD is written as an implementation specification for Claude Code to build an AI-powered intraday decision support platform for XAU/USD. The application is not an automated trading bot and must never execute trades. It aggregates technical, macroeconomic, monetary policy, and geopolitical information into an explainable decision-support interface.
## Objectives
Aggregate live market data.
Detect technical structures (trend, support/resistance, BOS, CHoCH, order blocks, FVGs).
Interpret economic calendar, Fed expectations, and Reuters news.
Produce confidence-scored bullish/bearish/neutral bias with explanations.
Provide trade planning and journaling.
## Core Modules
Dashboard
TradingView chart integration
Technical Analysis Engine
Economic Calendar Engine
FedWatch Module
Reuters News Intelligence
AI Decision Engine
Trade Planner
Trading Journal
Settings
## Integrations
TradingView charting library for visualization.
Economic calendar provider (modular).
CME FedWatch API.
Reuters news feed/API.
LLM (Claude/OpenAI) for reasoning.
PostgreSQL + Redis + FastAPI backend.
## AI Decision Engine
Score technicals, macro, Fed, and news independently.
Generate overall bias and confidence 0-100.
Explain every conclusion with evidence.
Never guarantee profitable trades.
## Technical Requirements
Frontend: Next.js + React + TypeScript
Backend: FastAPI
Database: PostgreSQL
Caching: Redis
Containerized with Docker
Desktop-first responsive UI
## Claude Code Build Instructions
Build incrementally using modular architecture.
Strong typing with TypeScript and Pydantic.
Separate data ingestion, analytics, AI reasoning, and UI.
Design every module to allow swapping data providers.
Write unit tests for analytical logic.
Provide configuration via environment variables only.
## Development Roadmap
Phase 1: Dashboard + TradingView
Phase 2: Technical engine
Phase 3: Economic calendar + FedWatch
Phase 4: Reuters + AI reasoning
Phase 5: Journal + Analytics
Phase 6: Polish, testing, deployment
