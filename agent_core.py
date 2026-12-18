import json
import os
import tempfile
from pathlib import Path
from typing import Any

import requests
import yfinance as yf


def atomic_write_json(path: str | Path, data: dict[str, Any]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=destination.parent,
        delete=False,
    ) as temporary:
        json.dump(data, temporary)
        temporary.write("\n")
        temporary_path = temporary.name

    os.replace(temporary_path, destination)


def _history(symbol: str, period: str, interval: str):
    ticker = yf.Ticker(symbol)
    if hasattr(ticker, "history"):
        data = ticker.history(period=period, interval=interval, auto_adjust=False)
        if data is not None and not getattr(data, "empty", True):
            return data

    data = yf.download(
        symbol,
        period=period,
        interval=interval,
        progress=False,
        auto_adjust=False,
    )
    return data if data is not None and not getattr(data, "empty", True) else None


def _close_and_change(data, symbol: str) -> dict[str, Any]:
    if data is None:
        return {"symbol": symbol, "ok": False, "price": 0.0, "chg": 0.0}

    closes = data["Close"]
    if getattr(closes, "ndim", 1) > 1:
        closes = closes.iloc[:, 0]
    closes = closes.dropna()
    if len(closes) == 0:
        return {"symbol": symbol, "ok": False, "price": 0.0, "chg": 0.0}

    price = float(closes.iloc[-1])
    if len(closes) > 1:
        previous = float(closes.iloc[-2])
        change = ((price - previous) / previous * 100) if previous else 0.0
    else:
        change = 0.0
    return {"symbol": symbol, "ok": True, "price": price, "chg": change}


def fetch_daily_cues() -> dict[str, dict[str, Any]]:
    symbols = {
        "NIFTY": "^NSEI",
        "NIFTY50": "^NSEI",
        "BANKNIFTY": "^NSEBANK",
        "SP500": "^GSPC",
        "VIX": "^INDIAVIX",
    }

    cues: dict[str, dict[str, Any]] = {}
    for name, symbol in symbols.items():
        if name == "NIFTY50":
            continue
        try:
            cues[name] = _close_and_change(_history(symbol, "5d", "1d"), symbol)
            cues[name].pop("symbol", None)
        except Exception:
            cues[name] = {"ok": False, "price": 0.0, "chg": 0.0}

    return cues


def fetch_intraday_nifty() -> dict[str, Any]:
    try:
        data = _history("^NSEI", "1d", "5m")
        if data is None:
            return {"ok": False}

        required = ("Open", "High", "Low", "Close")
        columns = {}
        for name in required:
            series = data[name]
            if getattr(series, "ndim", 1) > 1:
                series = series.iloc[:, 0]
            columns[name] = series.dropna()
        length = min(len(columns[name]) for name in required)
        if length == 0:
            return {"ok": False}

        opening_bars = min(3, length)
        orb_high = float(columns["High"].iloc[:opening_bars].max())
        orb_low = float(columns["Low"].iloc[:opening_bars].min())
        return {
            "ok": True,
            "open": float(columns["Open"].iloc[0]),
            "close": float(columns["Close"].iloc[-1]),
            "high": float(columns["High"].iloc[:length].max()),
            "low": float(columns["Low"].iloc[:length].min()),
            "orb_high": orb_high,
            "orb_low": orb_low,
        }
    except Exception:
        return {"ok": False}


def send_telegram(message: str) -> bool:
    bot_token = os.environ.get("BOT_TOKEN", "").strip()
    chat_id = os.environ.get("CHAT_ID", "").strip()
    if not bot_token or not chat_id:
        print("Telegram skipped: BOT_TOKEN and CHAT_ID are not configured.")
        return False

    try:
        response = requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": message},
            timeout=15,
        )
        response.raise_for_status()
        return True
    except requests.RequestException as error:
        print(f"Telegram delivery failed: {error}")
        return False
