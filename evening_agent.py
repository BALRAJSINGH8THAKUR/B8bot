import json
from pathlib import Path
from agent_core import atomic_write_json, fetch_intraday_nifty, send_telegram

def run():
    plan_path = Path("plan.json")
    if not plan_path.exists():
        send_telegram("No morning plan found today.")
        return

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    intra = fetch_intraday_nifty()
    if not intra.get("ok"):
        send_telegram(f"Evening report skipped for {plan['date']}: no IST intraday bars.")
        return

    orb_high, orb_low = float(plan["orb_high"]), float(plan["orb_low"])
    broke_up = intra["high"] > orb_high + 5
    broke_down = intra["low"] < orb_low - 5
    nifty_move = intra["close"] - intra["open"]

    if broke_up and nifty_move > 30:
        result, grade = "PLAN WORKED - CE Breakout gave profit", "A"
    elif broke_down and nifty_move < -30:
        result, grade = "PLAN WORKED - PE Breakout gave profit", "A"
    elif broke_up or broke_down:
        result, grade = "BREAKOUT HAPPENED BUT FAKE - Came back inside ORB", "C"
    else:
        result, grade = "NO BREAKOUT - Range day, no trade", "B"

    msg = (
        f"EVENING REPORT - {plan['date']}\n\n"
        f"Morning Plan:\n"
        f"Sentiment: {plan['sentiment']}\n"
        f"ORB: {orb_high:.0f} / {orb_low:.0f} | VIX: {plan['vix']}\n\n"
        f"What Happened:\n"
        f"Nifty Open: {intra['open']:.0f} -> Close: {intra['close']:.0f} ({nifty_move:+.0f} pts)\n"
        f"Day High: {intra['high']:.0f} | Day Low: {intra['low']:.0f}\n"
        f"Broke Up: {'Yes' if broke_up else 'No'} | Broke Down: {'Yes' if broke_down else 'No'}\n\n"
        f"Verdict:\n{result}\nGrade: {grade}\n\n"
        f"Reply locally or in notes with +350, -400, or no trade."
    )
    print(msg)
    send_telegram(msg)

    entry = {
        "date": plan["date"],
        "plan": plan["sentiment"],
        "nifty_move": round(nifty_move, 2),
        "verdict": result,
        "grade": grade,
    }
    with open("trade_log.json", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


if __name__ == "__main__":
    run()
