import json
import cambc
from cambc import game_map, Team

def init_champion(me):
    if int(me) == 0:
        altars = [p for p in game_map.altars().positions()]
        camps = game_map.camp_groups()
        total_gold = sum(g.gold_value() for g in camps)
        total_gems = sum(g.gem_value() for g in camps)
        data = {
            "name": cambc.map_name() if hasattr(cambc, "map_name") else "unknown",
            "w": game_map.width(),
            "h": game_map.height(),
            "altars": len(altars),
            "altar_coords": [(p.x, p.y) for p in altars],
            "camp_groups": len(camps),
            "total_gold": total_gold,
            "total_gems": total_gems,
        }
        print("PROBE_DATA:" + json.dumps(data))

def run_champion(me):
    pass
