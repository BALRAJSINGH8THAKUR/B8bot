import json
import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
import yfinance as yf

IST = ZoneInfo("Asia/Kolkata")
SYMBOLS = {
    "NIFTY": "^NSEI",
    "BANKNIFTY": "^NSEBANK",
    "VIX": "^INDIAVIX",
    "SP500": "^GSPC",
}

def get_telegram_config():
    token = os.getenv("BOT_TOKEN", "AAFEkZW946xqXpEk65RveUwOt4lUv-ISdOY").strip()
    chat_id = os.getenv("CHAT_ID", "9259551909").strip()
    if not token or not chat_id:
        raise RuntimeError("Missing BOT_TOKEN or CHAT_ID environment variables.")
    return token, chat_id

def send_telegram(msg: str) -> None:
    token, chat_id = get_telegram_config()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": msg[:4000], "disable_web_page_preview": True}
    for attempt in range(3):
        resp = requests.post(url, json=payload, timeout=15)
        if resp.ok:
            return
        time.sleep(2 ** attempt)
    resp.raise_for_status()

def fetch_daily_cues() -> dict:
    cues = {}
    for name, sym in SYMBOLS.items():
        try:
            df = yf.Ticker(sym).history(period="5d", interval="1d", auto_adjust=True)
            closes = df["Close"].dropna()
            if len(closes) >= 2:
                prev, last = float(closes.iloc[-2]), float(closes.iloc[-1])
                chg = ((last - prev) / prev) * 100 if prev else 0.0
                cues[name] = {"price": round(last, 2), "chg": round(chg, 2), "ok": True}
            else:
                cues[name] = {"price": 0.0, "chg": 0.0, "ok": False}
        except Exception as exc:
            cues[name] = {"price": 0.0, "chg": 0.0, "ok": False, "err": str(exc)}
    return cues

def fetch_intraday_nifty() -> dict:
    df = yf.Ticker("^NSEI").history(period="2d", interval="15m", auto_adjust=True).dropna(how="all")
    if df.empty:
        return {"ok": False}
    ist_index = df.index.tz_convert(IST) if df.index.tzinfo else df.index.tz_localize("UTC").tz_convert(IST)
    today_str = datetime.now(IST).strftime("%Y-%m-%d")
    today_df = df[ist_index.strftime("%Y-%m-%d") == today_str]
    if today_df.empty:
        return {"ok": False}
    return {
        "ok": True,
        "bars": len(today_df),
        "open": float(today_df["Open"].iloc[0]),
        "high": float(today_df["High"].max()),
        "low": float(today_df["Low"].min()),
        "close": float(today_df["Close"].iloc[-1]),
        "orb_high": float(today_df["High"].iloc[0]),
        "orb_low": float(today_df["Low"].iloc[0]),
    }

def atomic_write_json(path: str, data: dict) -> None:
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)
