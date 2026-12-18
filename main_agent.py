from datetime import date
from agent_core import (
    atomic_write_json,
    fetch_daily_cues,
    fetch_intraday_nifty,
    send_telegram,
)

def run():
    cues = fetch_daily_cues()
    vix = cues["VIX"]["price"]
    nifty_chg = cues["NIFTY"]["chg"]

    if vix > 16 and cues["VIX"]["ok"]:
        sentiment = "HIGH VIX - No Options"
    elif abs(nifty_chg) < 0.5:
        sentiment = "FLAT - Wait for ORB"
    elif nifty_chg > 0.5:
        sentiment = "GAP UP - Prefer CE"
    else:
        sentiment = "GAP DOWN - Prefer PE"

    intra = fetch_intraday_nifty()
    orb_high = intra["orb_high"] if intra.get("ok") else 0.0
    orb_low = intra["orb_low"] if intra.get("ok") else 0.0

    plan_data = {
        "date": str(date.today()),
        "nifty_last": cues["NIFTY"]["price"],
        "vix": vix,
        "sentiment": sentiment,
        "orb_high": orb_high,
        "orb_low": orb_low,
        "data_ok": cues["NIFTY"]["ok"] and intra.get("ok", False),
        "plan": (
            "CE if > orb_high+5 else PE if < orb_low-5"
            if (not cues["VIX"]["ok"] or vix <= 16)
            else "NO TRADE - VIX HIGH"
        ),
    }
    atomic_write_json("plan.json", plan_data)

    msg = (
        f"MORNING PLAN - {date.today()}\n\n"
        f"Nifty: {cues['NIFTY']['price']} ({nifty_chg:+}%) | VIX: {vix}\n"
        f"BankNifty: {cues['BANKNIFTY']['price']} | SP500: {cues['SP500']['chg']:+}%\n"
        f"Sentiment: {sentiment}\n"
        f"ORB High: {orb_high:.0f} | ORB Low: {orb_low:.0f}\n\n"
        f"{plan_data['plan']}\nMax Risk: Rs 400 | Exit by 11:30 AM"
    )
    print(msg)
    send_telegram(msg)

if __name__ == "__main__":
    run()
