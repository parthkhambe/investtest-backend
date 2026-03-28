#!/usr/bin/env python3
"""
Downloads the official NSE equity list and saves it to data/nse_stocks.json.
Run from the project root: python scripts/download_nse_stocks.py
"""

import csv
import json
import os
import sys

import requests

NSE_CSV_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "nse_stocks.json")


def download_and_save():
    print(f"Downloading NSE equity list from {NSE_CSV_URL} ...")
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }
    response = requests.get(NSE_CSV_URL, headers=headers, timeout=30)
    response.raise_for_status()

    lines = response.text.splitlines()
    reader = csv.DictReader(lines)

    stocks = []
    for row in reader:
        symbol = row.get("SYMBOL", "").strip()
        name = row.get("NAME OF COMPANY", "").strip()
        if not symbol or not name:
            continue
        stocks.append({"symbol": symbol, "company_name": name})

    output_path = os.path.normpath(OUTPUT_PATH)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(stocks, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(stocks)} stocks to {output_path}")
    return len(stocks)


if __name__ == "__main__":
    try:
        count = download_and_save()
        sys.exit(0)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
