import os
import json
import urllib.request

LEAGUE_ID = os.environ.get("FPL_LEAGUE_ID")
if not LEAGUE_ID:
    raise ValueError("Missing FPL_LEAGUE_ID environment variable")

HEADERS = {"User-Agent": "Mozilla/5.0"}

def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.loads(res.read().decode("utf-8"))

def main():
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

    output = {
        "league_name": league_name,
        "max_gw": max_gw,
        "managers": managers
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Successfully updated data.json for {league_name} up to GW{max_gw}")

if __name__ == "__main__":
    main()
