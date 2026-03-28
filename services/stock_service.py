import json
import os

import yfinance as yf

from .cache_service import cache_get, cache_set

_NSE_STOCKS_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "nse_stocks.json")

# Fallback top-50 hardcoded stocks used when nse_stocks.json doesn't exist
_FALLBACK_STOCKS = [
    {"symbol": "RELIANCE", "company_name": "Reliance Industries"},
    {"symbol": "TCS", "company_name": "Tata Consultancy Services"},
    {"symbol": "HDFCBANK", "company_name": "HDFC Bank"},
    {"symbol": "INFY", "company_name": "Infosys"},
    {"symbol": "ICICIBANK", "company_name": "ICICI Bank"},
    {"symbol": "HINDUNILVR", "company_name": "Hindustan Unilever"},
    {"symbol": "ITC", "company_name": "ITC Limited"},
    {"symbol": "SBIN", "company_name": "State Bank of India"},
    {"symbol": "BHARTIARTL", "company_name": "Bharti Airtel"},
    {"symbol": "BAJFINANCE", "company_name": "Bajaj Finance"},
    {"symbol": "KOTAKBANK", "company_name": "Kotak Mahindra Bank"},
    {"symbol": "LT", "company_name": "Larsen and Toubro"},
    {"symbol": "AXISBANK", "company_name": "Axis Bank"},
    {"symbol": "ASIANPAINT", "company_name": "Asian Paints"},
    {"symbol": "MARUTI", "company_name": "Maruti Suzuki"},
    {"symbol": "TITAN", "company_name": "Titan Company"},
    {"symbol": "NESTLEIND", "company_name": "Nestle India"},
    {"symbol": "WIPRO", "company_name": "Wipro"},
    {"symbol": "ULTRACEMCO", "company_name": "UltraTech Cement"},
    {"symbol": "SUNPHARMA", "company_name": "Sun Pharmaceutical"},
    {"symbol": "TATAMOTORS", "company_name": "Tata Motors"},
    {"symbol": "ADANIENT", "company_name": "Adani Enterprises"},
    {"symbol": "HCLTECH", "company_name": "HCL Technologies"},
    {"symbol": "DRREDDY", "company_name": "Dr Reddys Laboratories"},
    {"symbol": "CIPLA", "company_name": "Cipla"},
    {"symbol": "EICHERMOT", "company_name": "Eicher Motors"},
    {"symbol": "BAJAJFINSV", "company_name": "Bajaj Finserv"},
    {"symbol": "HEROMOTOCO", "company_name": "Hero MotoCorp"},
    {"symbol": "BRITANNIA", "company_name": "Britannia Industries"},
    {"symbol": "DABUR", "company_name": "Dabur India"},
    {"symbol": "PIDILITIND", "company_name": "Pidilite Industries"},
    {"symbol": "TATACONSUM", "company_name": "Tata Consumer Products"},
    {"symbol": "IRCTC", "company_name": "Indian Railway Catering"},
    {"symbol": "ZOMATO", "company_name": "Zomato"},
    {"symbol": "NYKAA", "company_name": "FSN E-Commerce Ventures"},
    {"symbol": "DELHIVERY", "company_name": "Delhivery"},
    {"symbol": "TATAPOWER", "company_name": "Tata Power"},
    {"symbol": "ADANIGREEN", "company_name": "Adani Green Energy"},
    {"symbol": "ADANIPORTS", "company_name": "Adani Ports"},
    {"symbol": "POWERGRID", "company_name": "Power Grid Corporation"},
    {"symbol": "NTPC", "company_name": "NTPC Limited"},
    {"symbol": "ONGC", "company_name": "Oil and Natural Gas"},
    {"symbol": "COALINDIA", "company_name": "Coal India"},
    {"symbol": "BPCL", "company_name": "Bharat Petroleum"},
    {"symbol": "TECHM", "company_name": "Tech Mahindra"},
    {"symbol": "DIVISLAB", "company_name": "Divis Laboratories"},
    {"symbol": "HAVELLS", "company_name": "Havells India"},
    {"symbol": "BAJAJ-AUTO", "company_name": "Bajaj Auto"},
    {"symbol": "TVSMOTORS", "company_name": "TVS Motor Company"},
    {"symbol": "M&M", "company_name": "Mahindra and Mahindra"},
    {"symbol": "BANKBARODA", "company_name": "Bank of Baroda"},
    {"symbol": "PNB", "company_name": "Punjab National Bank"},
    {"symbol": "FEDERALBNK", "company_name": "Federal Bank"},
    {"symbol": "IDFCFIRSTB", "company_name": "IDFC First Bank"},
    {"symbol": "MUTHOOTFIN", "company_name": "Muthoot Finance"},
    {"symbol": "JUBLFOOD", "company_name": "Jubilant Foodworks"},
    {"symbol": "INDIGO", "company_name": "IndiGo Airlines"},
    {"symbol": "VOLTAS", "company_name": "Voltas"},
    {"symbol": "BERGEPAINT", "company_name": "Berger Paints"},
    {"symbol": "GODREJCP", "company_name": "Godrej Consumer Products"},
    {"symbol": "MARICO", "company_name": "Marico"},
    {"symbol": "VBL", "company_name": "Varun Beverages"},
    {"symbol": "RADICO", "company_name": "Radico Khaitan"},
]

VALID_PERIODS = {"1y", "3y", "5y", "10y"}


def _load_nse_stocks() -> list:
    path = os.path.normpath(_NSE_STOCKS_PATH)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data:
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return _FALLBACK_STOCKS


# Loaded once at import time; reloaded on /stocks/refresh-list
NSE_STOCKS: list = _load_nse_stocks()


def reload_nse_stocks() -> int:
    """Reload NSE_STOCKS from disk after a refresh. Returns count."""
    global NSE_STOCKS
    NSE_STOCKS = _load_nse_stocks()
    return len(NSE_STOCKS)


def search_stocks(query: str) -> list:
    q = query.lower().strip()
    if not q:
        return []

    exact_symbol = []
    starts_symbol = []
    starts_name = []
    contains_rest = []

    for stock in NSE_STOCKS:
        sym_lower = stock["symbol"].lower()
        name_lower = stock["company_name"].lower()
        entry = {"symbol": stock["symbol"], "company_name": stock["company_name"]}

        if sym_lower == q:
            exact_symbol.append(entry)
        elif sym_lower.startswith(q):
            starts_symbol.append(entry)
        elif name_lower.startswith(q):
            starts_name.append(entry)
        elif q in sym_lower or q in name_lower:
            contains_rest.append(entry)

    ranked = exact_symbol + starts_symbol + starts_name + contains_rest
    return ranked[:15]


def get_stock_info(symbol: str) -> dict:
    cache_key = f"info:{symbol}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    ticker = yf.Ticker(f"{symbol}.NS")
    info = ticker.info

    company_name = (
        info.get("longName")
        or info.get("shortName")
        or symbol
    )
    current_price = (
        info.get("currentPrice")
        or info.get("regularMarketPrice")
        or info.get("previousClose")
    )

    if current_price is None:
        return None

    result = {
        "symbol": symbol,
        "company_name": company_name,
        "current_price": round(float(current_price), 2),
    }
    cache_set(cache_key, result, ttl_seconds=900)
    return result


def get_stock_history(symbol: str, period: str = "5y") -> list:
    if period not in VALID_PERIODS:
        period = "5y"

    cache_key = f"history:{symbol}:{period}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    ticker = yf.Ticker(f"{symbol}.NS")
    df = ticker.history(period=period)

    if df.empty:
        return None

    result = []
    for date, row in df.iterrows():
        close = row.get("Close")
        if close is None:
            continue
        try:
            close_val = float(close)
        except (TypeError, ValueError):
            continue
        if close_val != close_val:  # NaN check
            continue
        result.append({
            "date": date.strftime("%Y-%m-%d"),
            "close": round(close_val, 2),
        })

    cache_set(cache_key, result, ttl_seconds=3600)
    return result


def get_stock_history_range(symbol: str, start_date: str, end_date: str) -> list:
    cache_key = f"history_range:{symbol}:{start_date}:{end_date}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    ticker = yf.Ticker(f"{symbol}.NS")
    df = ticker.history(start=start_date, end=end_date)

    if df.empty:
        return None

    result = []
    for date, row in df.iterrows():
        close = row.get("Close")
        if close is None:
            continue
        try:
            close_val = float(close)
        except (TypeError, ValueError):
            continue
        if close_val != close_val:
            continue
        result.append({
            "date": date.strftime("%Y-%m-%d"),
            "close": round(close_val, 2),
        })

    cache_set(cache_key, result, ttl_seconds=3600)
    return result


def get_nifty_history_range(start_date: str, end_date: str) -> list:
    cache_key = f"history_range:^NSEI:{start_date}:{end_date}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    ticker = yf.Ticker("^NSEI")
    df = ticker.history(start=start_date, end=end_date)

    if df.empty:
        return None

    result = []
    for date, row in df.iterrows():
        close = row.get("Close")
        if close is None:
            continue
        try:
            close_val = float(close)
        except (TypeError, ValueError):
            continue
        if close_val != close_val:
            continue
        result.append({
            "date": date.strftime("%Y-%m-%d"),
            "close": round(close_val, 2),
        })

    cache_set(cache_key, result, ttl_seconds=3600)
    return result


def get_nifty_history(period: str = "5y") -> list:
    if period not in VALID_PERIODS:
        period = "5y"

    cache_key = f"history:^NSEI:{period}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    ticker = yf.Ticker("^NSEI")
    df = ticker.history(period=period)

    if df.empty:
        return None

    result = []
    for date, row in df.iterrows():
        close = row.get("Close")
        if close is None:
            continue
        try:
            close_val = float(close)
        except (TypeError, ValueError):
            continue
        if close_val != close_val:
            continue
        result.append({
            "date": date.strftime("%Y-%m-%d"),
            "close": round(close_val, 2),
        })

    cache_set(cache_key, result, ttl_seconds=3600)
    return result
