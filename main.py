import subprocess
import sys
import os
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List

from services.stock_service import (
    get_stock_info,
    get_stock_history,
    get_nifty_history,
    search_stocks,
    reload_nse_stocks,
    VALID_PERIODS,
)
from services.portfolio_service import calculate_performance, calculate_crash, calculate_live_performance

app = FastAPI(title="InvestTest API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "https://investtest.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Models ---

class StockWeight(BaseModel):
    symbol: str
    weight: float


class PerformanceRequest(BaseModel):
    stocks: List[StockWeight]
    period: str = "5y"


class CrashRequest(BaseModel):
    stocks: List[StockWeight]
    crash: str


class LivePerformanceRequest(BaseModel):
    stocks: List[StockWeight]
    creation_date: str


# --- Endpoints ---

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/stocks/search")
def stock_search(q: str = Query(..., min_length=1)):
    results = search_stocks(q)
    return results


@app.get("/stocks/refresh-list")
def refresh_stock_list():
    script = os.path.join(os.path.dirname(__file__), "scripts", "download_nse_stocks.py")
    try:
        result = subprocess.run(
            [sys.executable, script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            raise HTTPException(
                status_code=503,
                detail={"error": f"Download failed: {result.stderr.strip()}"},
            )
        count = reload_nse_stocks()
        return {
            "status": "ok",
            "count": count,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=503, detail={"error": "Download timed out"})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail={"error": str(e)})


@app.get("/stocks/nifty/history")
def nifty_history(period: str = Query("5y")):
    if period not in VALID_PERIODS:
        raise HTTPException(status_code=400, detail={"error": f"Invalid period. Use one of: {', '.join(VALID_PERIODS)}"})
    try:
        data = get_nifty_history(period)
        if data is None:
            raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})
        return data
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})


@app.get("/stocks/{symbol}")
def stock_info(symbol: str):
    symbol = symbol.upper()
    try:
        data = get_stock_info(symbol)
        if data is None:
            raise HTTPException(status_code=404, detail={"error": "Stock not found"})
        return data
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})


@app.get("/stocks/{symbol}/history")
def stock_history(symbol: str, period: str = Query("5y")):
    symbol = symbol.upper()
    if period not in VALID_PERIODS:
        raise HTTPException(status_code=400, detail={"error": f"Invalid period. Use one of: {', '.join(VALID_PERIODS)}"})
    try:
        data = get_stock_history(symbol, period)
        if data is None:
            raise HTTPException(status_code=404, detail={"error": "Stock not found"})
        return data
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})


@app.post("/portfolios/performance")
def portfolio_performance(body: PerformanceRequest):
    if body.period not in VALID_PERIODS:
        raise HTTPException(status_code=400, detail={"error": f"Invalid period. Use one of: {', '.join(VALID_PERIODS)}"})

    stocks = [{"symbol": s.symbol.upper(), "weight": s.weight} for s in body.stocks]
    total_weight = sum(s["weight"] for s in stocks)
    if abs(total_weight - 100) > 0.01:
        raise HTTPException(status_code=400, detail={"error": "Weights must sum to 100"})

    try:
        result = calculate_performance(stocks, body.period)
        return result
    except ValueError as e:
        msg = str(e)
        if msg.startswith("no_data:"):
            sym = msg.split(":")[1]
            raise HTTPException(status_code=404, detail={"error": f"Stock not found: {sym}"})
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})
    except Exception:
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})


@app.post("/portfolios/crash")
def portfolio_crash(body: CrashRequest):
    stocks = [{"symbol": s.symbol.upper(), "weight": s.weight} for s in body.stocks]
    total_weight = sum(s["weight"] for s in stocks)
    if abs(total_weight - 100) > 0.01:
        raise HTTPException(status_code=400, detail={"error": "Weights must sum to 100"})

    try:
        result = calculate_crash(stocks, body.crash)
        # calculate_crash returns an error dict for insufficient data instead of raising
        if "error" in result:
            return result
        return result
    except ValueError as e:
        msg = str(e)
        if msg.startswith("unknown_crash:"):
            raise HTTPException(status_code=400, detail={"error": f"Unknown crash scenario: {body.crash}"})
        if msg.startswith("no_data:"):
            sym = msg.split(":")[1]
            raise HTTPException(status_code=404, detail={"error": f"Stock not found: {sym}"})
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})
    except Exception:
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})


@app.post("/portfolios/live-performance")
def portfolio_live_performance(body: LivePerformanceRequest):
    stocks = [{"symbol": s.symbol.upper(), "weight": s.weight} for s in body.stocks]
    total_weight = sum(s["weight"] for s in stocks)
    if abs(total_weight - 100) > 0.01:
        raise HTTPException(status_code=400, detail={"error": "Weights must sum to 100"})

    try:
        result = calculate_live_performance(stocks, body.creation_date)
        # Returns error dict for not_enough_data
        if "error" in result:
            return result
        return result
    except ValueError as e:
        msg = str(e)
        if msg.startswith("no_data:"):
            sym = msg.split(":")[1]
            raise HTTPException(status_code=404, detail={"error": f"Stock not found: {sym}"})
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})
    except Exception:
        raise HTTPException(status_code=503, detail={"error": "Data temporarily unavailable"})
