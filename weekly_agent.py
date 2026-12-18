import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from agent_core import send_telegram

def run():
    log_path = Path("trade_log.json")
    if not log_path.exists():
        send_telegram("No trades logged this week yet.")
        return

    cutoff = date.today() - timedelta(days=7)
    logs = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        try:
            if date.fromisoformat(row["date"]) >= cutoff:
                logs.append(row)
        except (KeyError, ValueError):
            logs.append(row)

    if not logs:
        send_telegram("No logs in the last 7 days.")
        return

    grades = Counter(x.get("grade", "") for x in logs)
    a_count = grades.get("A", 0)
    win_rate = (a_count / len(logs)) * 100
    avg_move = sum(float(x.get("nifty_move", 0)) for x in logs) / len(logs)

    ce_days = [x for x in logs if "CE" in x.get("plan", "")]
    pe_days = [x for x in logs if "PE" in x.get("plan", "")]
    ce_wins = sum(1 for x in ce_days if x.get("grade") == "A")
    pe_wins = sum(1 for x in pe_days if x.get("grade") == "A")

    if win_rate >= 60:
        advice = "Keep same strategy. Keep max risk Rs 400."
    elif win_rate >= 40:
        advice = "Average week. Trade only when VIX < 14 and ORB Range < 60."
    else:
        advice = "Strategy struggling. Paper trade only next week."

    if ce_wins > pe_wins:
        edge = "CE Breakout (Gap Up days) leads."
    elif pe_wins > ce_wins:
        edge = "PE Breakout (Gap Down days) leads."
    else:
        edge = "No clear edge yet; collect more logs."

    msg = (
        f"WEEKLY REPORT - Week of {date.today()}\n\n"
        f"Logs (7d): {len(logs)} | Grade A: {a_count} | Win Rate: {win_rate:.0f}%\n"
        f"Avg Nifty Move: {avg_move:+.0f} pts\n"
        f"CE: {ce_wins}/{len(ce_days)} | PE: {pe_wins}/{len(pe_days)}\n\n"
        f"Edge: {edge}\nNext Week: {advice}"
    )
    print(msg)
    send_telegram(msg)

if __name__ == "__main__":
    run()
