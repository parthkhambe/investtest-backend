from datetime import date as date_type

from .stock_service import get_stock_history, get_stock_history_range, get_nifty_history, get_nifty_history_range
from .cache_service import cache_get, cache_set

CRASHES = {
    "covid_2020": {
        "name": "COVID-19 Crash 2020",
        "start": "2020-01-02",
        "bottom": "2020-03-23",
        "end": "2020-11-01",
    },
    "financial_2008": {
        "name": "Global Financial Crisis 2008",
        "start": "2008-01-02",
        "bottom": "2009-03-09",
        "end": "2010-06-01",
    },
    "correction_2022": {
        "name": "Market Correction 2022",
        "start": "2022-01-03",
        "bottom": "2022-06-17",
        "end": "2023-01-01",
    },
    "correction_2015": {
        "name": "Market Correction 2015-16",
        "start": "2015-01-02",
        "bottom": "2016-02-29",
        "end": "2016-12-01",
    },
}

# Crashes that are known to have limited coverage for newer stocks
_NEWER_CRASHES = {"financial_2008", "correction_2015"}
# Always-safe fallbacks to suggest
_SAFE_CRASHES = ["covid_2020", "correction_2022"]


def _history_to_dict(history: list) -> dict:
    return {entry["date"]: entry["close"] for entry in history}


def _find_closest_date(date_str: str, sorted_dates: list) -> str:
    for d in sorted_dates:
        if d >= date_str:
            return d
    return sorted_dates[-1] if sorted_dates else None


def _check_data_coverage(stock_histories: dict, reference_dates: set, start_date: str, end_date: str) -> list:
    """Return symbols that have < 60% of expected trading days in the crash range."""
    expected = len([d for d in reference_dates if start_date <= d <= end_date])
    if expected == 0:
        return list(stock_histories.keys())

    insufficient = []
    for sym, hist in stock_histories.items():
        actual = len([d for d in hist if start_date <= d <= end_date])
        if actual < 0.6 * expected:
            insufficient.append(sym)
    return insufficient


def calculate_performance(stocks_with_weights: list, period: str) -> dict:
    stock_histories = {}
    for item in stocks_with_weights:
        symbol = item["symbol"]
        history = get_stock_history(symbol, period)
        if not history:
            raise ValueError(f"no_data:{symbol}")
        stock_histories[symbol] = _history_to_dict(history)

    nifty_history = get_nifty_history(period)
    if not nifty_history:
        raise ValueError("no_data:NIFTY")
    nifty_dict = _history_to_dict(nifty_history)

    date_sets = [set(h.keys()) for h in stock_histories.values()]
    date_sets.append(set(nifty_dict.keys()))
    common_dates = sorted(set.intersection(*date_sets))

    if len(common_dates) < 2:
        raise ValueError("insufficient_data")

    first_date = common_dates[0]
    base_prices = {sym: hist[first_date] for sym, hist in stock_histories.items()}
    nifty_base = nifty_dict[first_date]
    weights = {item["symbol"]: item["weight"] / 100 for item in stocks_with_weights}

    chart_data = []
    portfolio_values = []

    for date in common_dates:
        portfolio_val = sum(
            (stock_histories[sym][date] / base_prices[sym]) * 100 * weights[sym]
            for sym in stock_histories
        )
        nifty_val = (nifty_dict[date] / nifty_base) * 100
        chart_data.append({
            "date": date,
            "portfolio": round(portfolio_val, 4),
            "nifty": round(nifty_val, 4),
        })
        portfolio_values.append(portfolio_val)

    final_value = portfolio_values[-1]
    nifty_final = chart_data[-1]["nifty"]

    years = len(common_dates) / 252
    cagr = ((final_value / 100) ** (1 / years) - 1) * 100 if years > 0 else 0

    peak = portfolio_values[0]
    max_drawdown = 0.0
    for val in portfolio_values:
        if val > peak:
            peak = val
        drawdown = (val - peak) / peak * 100
        if drawdown < max_drawdown:
            max_drawdown = drawdown

    best_day = {"date": common_dates[1], "return_percent": 0.0}
    worst_day = {"date": common_dates[1], "return_percent": 0.0}
    for i in range(1, len(portfolio_values)):
        daily_return = (portfolio_values[i] - portfolio_values[i - 1]) / portfolio_values[i - 1] * 100
        if daily_return > best_day["return_percent"]:
            best_day = {"date": common_dates[i], "return_percent": round(daily_return, 2)}
        if daily_return < worst_day["return_percent"]:
            worst_day = {"date": common_dates[i], "return_percent": round(daily_return, 2)}

    total_return = round(final_value - 100, 2)
    nifty_return = round(nifty_final - 100, 2)

    return {
        "chart_data": chart_data,
        "metrics": {
            "total_return_percent": total_return,
            "nifty_return_percent": nifty_return,
            "vs_nifty": round(total_return - nifty_return, 2),
            "cagr": round(cagr, 2),
            "max_drawdown": round(max_drawdown, 2),
            "best_day": best_day,
            "worst_day": worst_day,
            "investment_of_100000": round(100000 * final_value / 100, 2),
        },
    }


def calculate_crash(stocks_with_weights: list, crash_id: str) -> dict:
    if crash_id not in CRASHES:
        raise ValueError(f"unknown_crash:{crash_id}")

    crash = CRASHES[crash_id]
    start_date = crash["start"]
    bottom_date = crash["bottom"]
    end_date = crash["end"]

    # Fetch histories for the crash date range directly.
    # Stocks with no data in that range get an empty dict — treated as zero coverage below.
    stock_histories = {}
    for item in stocks_with_weights:
        symbol = item["symbol"]
        history = get_stock_history_range(symbol, start_date, end_date)
        stock_histories[symbol] = _history_to_dict(history) if history else {}

    nifty_raw = get_nifty_history_range(start_date, end_date)
    if not nifty_raw:
        raise ValueError("no_data:NIFTY")
    nifty_dict = _history_to_dict(nifty_raw)

    # Data availability check: use Nifty as the reference for expected trading days
    insufficient = _check_data_coverage(stock_histories, set(nifty_dict.keys()), start_date, end_date)
    if insufficient:
        crash_label = crash["name"]
        return {
            "error": "insufficient_data",
            "message": (
                f"One or more stocks in your portfolio don't have data going back to the {crash_label}. "
                f"Try selecting COVID 2020 or Correction 2022 which work for all stocks."
            ),
            "available_crashes": _SAFE_CRASHES,
        }

    # Find common dates across all stocks + Nifty within the crash range
    date_sets = [set(h.keys()) for h in stock_histories.values()]
    date_sets.append(set(nifty_dict.keys()))
    all_common = sorted(set.intersection(*date_sets))
    crash_dates = [d for d in all_common if start_date <= d <= end_date]

    if len(crash_dates) < 2:
        return {
            "error": "insufficient_data",
            "message": (
                f"Not enough overlapping trading data for the {crash['name']}. "
                f"Try selecting COVID 2020 or Correction 2022 which work for all stocks."
            ),
            "available_crashes": _SAFE_CRASHES,
        }

    actual_start = crash_dates[0]
    base_prices = {sym: hist[actual_start] for sym, hist in stock_histories.items()}
    nifty_base = nifty_dict[actual_start]
    weights = {item["symbol"]: item["weight"] / 100 for item in stocks_with_weights}

    chart_data = []
    portfolio_values = []

    for date in crash_dates:
        portfolio_val = sum(
            (stock_histories[sym][date] / base_prices[sym]) * 100 * weights[sym]
            for sym in stock_histories
        )
        nifty_val = (nifty_dict[date] / nifty_base) * 100
        chart_data.append({
            "date": date,
            "portfolio": round(portfolio_val, 4),
            "nifty": round(nifty_val, 4),
        })
        portfolio_values.append(portfolio_val)

    bottom_actual = _find_closest_date(bottom_date, crash_dates)
    bottom_idx = crash_dates.index(bottom_actual) if bottom_actual in crash_dates else 0
    bottom_value = portfolio_values[bottom_idx]
    end_value = portfolio_values[-1]
    nifty_at_bottom = chart_data[bottom_idx]["nifty"]
    days_to_bottom = bottom_idx

    days_to_recover = None
    for i in range(bottom_idx, len(portfolio_values)):
        if portfolio_values[i] >= 100:
            days_to_recover = i - bottom_idx
            break

    drawdown_at_bottom = round(bottom_value - 100, 2)
    recovery_return = round(end_value - 100, 2)
    nifty_drawdown = round(nifty_at_bottom - 100, 2)

    lesson = (
        f"If you panic sold at the bottom, you locked in a {drawdown_at_bottom}% loss. "
        f"If you held, you recovered fully and ended {recovery_return}% higher."
        if recovery_return >= 0
        else f"If you panic sold at the bottom, you locked in a {drawdown_at_bottom}% loss. "
             f"If you held, your portfolio stood at {recovery_return}% by the end of the period."
    )

    return {
        "crash_name": crash["name"],
        "chart_data": chart_data,
        "metrics": {
            "drawdown_at_bottom": drawdown_at_bottom,
            "recovery_return": recovery_return,
            "nifty_drawdown": nifty_drawdown,
            "panic_sold_loss": drawdown_at_bottom,
            "held_gain": recovery_return,
            "days_to_bottom": days_to_bottom,
            "days_to_recover": days_to_recover,
        },
        "lesson": lesson,
    }


def calculate_live_performance(stocks_with_weights: list, creation_date: str) -> dict:
    # Build cache key from sorted stocks + creation_date
    sorted_stocks = sorted(stocks_with_weights, key=lambda x: x["symbol"])
    cache_key = "live:" + ":".join(
        f"{s['symbol']}:{s['weight']}" for s in sorted_stocks
    ) + f":{creation_date}"

    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    today = date_type.today().isoformat()

    # Fetch histories from creation_date up to today (yfinance end is exclusive → gives yesterday's close)
    stock_histories = {}
    for item in stocks_with_weights:
        symbol = item["symbol"]
        history = get_stock_history_range(symbol, creation_date, today)
        if not history:
            raise ValueError(f"no_data:{symbol}")
        stock_histories[symbol] = _history_to_dict(history)

    nifty_raw = get_nifty_history_range(creation_date, today)
    if not nifty_raw:
        raise ValueError("no_data:NIFTY")
    nifty_dict = _history_to_dict(nifty_raw)

    # Common dates across all stocks + Nifty
    date_sets = [set(h.keys()) for h in stock_histories.values()]
    date_sets.append(set(nifty_dict.keys()))
    common_dates = sorted(set.intersection(*date_sets))

    if len(common_dates) < 2:
        return {
            "error": "not_enough_data",
            "message": "Come back after 2 trading days to see performance",
        }

    first_date = common_dates[0]
    base_prices = {sym: hist[first_date] for sym, hist in stock_histories.items()}
    nifty_base = nifty_dict[first_date]
    weights = {item["symbol"]: item["weight"] / 100 for item in stocks_with_weights}

    chart_data = []
    portfolio_values = []

    for date in common_dates:
        portfolio_val = sum(
            (stock_histories[sym][date] / base_prices[sym]) * 100 * weights[sym]
            for sym in stock_histories
        )
        nifty_val = (nifty_dict[date] / nifty_base) * 100
        chart_data.append({
            "date": date,
            "portfolio": round(portfolio_val, 4),
            "nifty": round(nifty_val, 4),
        })
        portfolio_values.append(portfolio_val)

    final_value = portfolio_values[-1]
    nifty_final = chart_data[-1]["nifty"]

    best_day = {"date": common_dates[1], "return_percent": 0.0}
    worst_day = {"date": common_dates[1], "return_percent": 0.0}
    for i in range(1, len(portfolio_values)):
        daily_return = (portfolio_values[i] - portfolio_values[i - 1]) / portfolio_values[i - 1] * 100
        if daily_return > best_day["return_percent"]:
            best_day = {"date": common_dates[i], "return_percent": round(daily_return, 2)}
        if daily_return < worst_day["return_percent"]:
            worst_day = {"date": common_dates[i], "return_percent": round(daily_return, 2)}

    result = {
        "days_tracked": len(common_dates),
        "total_return_percent": round(final_value - 100, 2),
        "nifty_return_percent": round(nifty_final - 100, 2),
        "current_value_of_100000": round(100000 * final_value / 100, 2),
        "best_day": best_day,
        "worst_day": worst_day,
        "chart_data": chart_data,
    }

    cache_set(cache_key, result, ttl_seconds=3600)
    return result
