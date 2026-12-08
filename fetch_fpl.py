import os
import json
import urllib.request

LEAGUE_ID = os.environ.get("FPL_LEAGUE_ID")
if not LEAGUE_ID:
    raise ValueError("Missing FPL_LEAGUE_ID environment variable")

LINE_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
LINE_TARGET_ID = os.environ.get("LINE_TARGET_ID")

HEADERS = {"User-Agent": "Mozilla/5.0"}

def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.loads(res.read().decode("utf-8"))

def get_latest_finished_gw():
    bootstrap = fetch_json("https://fantasy.premierleague.com/api/bootstrap-static/")
    finished_gws = [
        e["id"] for e in bootstrap.get("events", [])
        if e.get("finished") and e.get("data_checked")
    ]
    return max(finished_gws) if finished_gws else 0

def send_line_message(text):
    if not LINE_TOKEN or not LINE_TARGET_ID:
        print("LINE credentials not configured; skipping LINE notification.")
        return False

    url = "https://api.line.me/v2/bot/message/push"
    payload = json.dumps({
        "to": LINE_TARGET_ID,
        "messages": [{"type": "text", "text": text}]
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {LINE_TOKEN}"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            print(f"LINE notification sent successfully (HTTP {res.status})")
            return True
    except Exception as e:
        print(f"Failed to send LINE notification: {e}")
        return False

def format_gw_summary(league_name, gw, managers):
    # Sort managers by net points for the finished GW (descending), tie-break by overall total
    ranked = []
    for m in managers:
        gw_data = m["history"].get(gw) or m["history"].get(str(gw))
        if gw_data:
            ranked.append({
                "team_name": m["team_name"],
                "player_name": m["player_name"],
                "net": gw_data["net"],
                "raw": gw_data["raw"],
                "hit": gw_data["hit"],
                "overall": m["overall_total"]
            })

    ranked.sort(key=lambda x: (x["net"], x["raw"]), reverse=True)

    lines = [f"☕ {league_name} — GW{gw} Final Results", ""]

    lines.append("🏆 TOP 3 (Free Coffee):")
    for i, m in enumerate(ranked[:3], 1):
        hit_str = f" (-{m['hit']})" if m["hit"] > 0 else ""
        lines.append(f"{i}. {m['team_name']} ({m['player_name']}): {m['net']} pts{hit_str}")

    if len(ranked) > 6:
        lines.append("")
        lines.append("😐 MIDDLE (Even):")
        for i, m in enumerate(ranked[3:-3], 4):
            hit_str = f" (-{m['hit']})" if m["hit"] > 0 else ""
            lines.append(f"{i}. {m['team_name']}: {m['net']} pts{hit_str}")

    if len(ranked) > 3:
        bottom_start = max(4, len(ranked) - 2)
        lines.append("")
        lines.append("💸 BOTTOM 3 (Owed Coffee):")
        for i, m in enumerate(ranked[-3:], bottom_start):
            hit_str = f" (-{m['hit']})" if m["hit"] > 0 else ""
            lines.append(f"{i}. {m['team_name']} ({m['player_name']}): {m['net']} pts{hit_str}")

    lines.append("")
    lines.append("📊 Full Table & Chart:")
    lines.append("https://pksng.github.io/fpl-dashboard/")
    return "\n".join(lines)

def main():
    # Read previous notification state if data.json exists
    last_notified_gw = 0
    if os.path.exists("data.json"):
        try:
            with open("data.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
                last_notified_gw = old_data.get("last_notified_gw", 0)
        except Exception:
            last_notified_gw = 0

    league_url = f"https://fantasy.premierleague.com/api/leagues-classic/{LEAGUE_ID}/standings/"
    league_data = fetch_json(league_url)
    
    league_name = league_data["league"]["name"]
    entries = league_data["standings"]["results"]
    
    managers = []
    max_gw = 0

    for entry in entries:
        entry_id = entry["entry"]
        history_url = f"https://fantasy.premierleague.com/api/entry/{entry_id}/history/"
        history_data = fetch_json(history_url)
        
        gw_records = {}
        for gw in history_data.get("current", []):
            event = gw["event"]
            if event > max_gw:
                max_gw = event
            raw_pts = gw["points"]
            hit_cost = gw["event_transfers_cost"]
            net_pts = raw_pts - hit_cost
            gw_records[event] = {
                "raw": raw_pts,
                "hit": hit_cost,
                "net": net_pts,
                "total": gw["total_points"]
            }
            
        managers.append({
            "id": entry_id,
            "team_name": entry["entry_name"],
            "player_name": entry["player_name"],
            "overall_total": entry["total"],
            "history": gw_records
        })

    latest_finished_gw = get_latest_finished_gw()
    if latest_finished_gw > last_notified_gw:
        msg = format_gw_summary(league_name, latest_finished_gw, managers)
        if send_line_message(msg):
            last_notified_gw = latest_finished_gw

    output = {
        "league_name": league_name,
        "max_gw": max_gw,
        "last_notified_gw": last_notified_gw,
        "managers": managers
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Successfully updated data.json for {league_name} up to GW{max_gw} (last notified: GW{last_notified_gw})")

if __name__ == "__main__":
    main()
