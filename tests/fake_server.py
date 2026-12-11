FAKE_SERVER = """
import json
import sys

for line in sys.stdin:
    envelope = json.loads(line)
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AG",
        "type": "response",
        "body": {
            "reply_to": envelope["id"],
            "ok": True,
            "result": {"pong": True},
        },
    }
    print(json.dumps(response), flush=True)
"""

FAKE_LIVE_SERVER = """
import json
import sys

WORLDS = [
    {
        "id": "w1",
        "name": "Live World",
        "status": "active",
        "created_at": "2026-12-10T00:00:00Z",
    }
]

SEASONS = [
    {
        "id": "s1",
        "world_id": "w1",
        "competition_id": "c1",
        "edition_id": "e1",
        "name": "2026-27",
        "status": "finished",
        "seed": 7,
        "starts_on": "2026-08-01",
        "ends_on": "2027-05-01",
    }
]

CLUBS = {
    "c1": "Atlético Cañón",
    "c2": "Deportivo Nopal",
    "c9": "Real Volcán",
}

TABLE = [
    {
        "position": 1,
        "club_id": "c9",
        "club_name": "Real Volcán",
        "played": 17,
        "won": 13,
        "drawn": 2,
        "lost": 2,
        "goals_for": 40,
        "goals_against": 12,
        "points": 41,
    },
    {
        "position": 2,
        "club_id": "c1",
        "club_name": "Atlético Cañón",
        "played": 17,
        "won": 12,
        "drawn": 2,
        "lost": 3,
        "goals_for": 35,
        "goals_against": 18,
        "points": 38,
    },
]

PLAYERS = [
    {
        "id": "p1",
        "name": "Juan Pérez",
        "position": "GK",
        "ability": 80,
        "potential": 85,
        "wage_cents": 1200000,
        "years_remaining": 2,
    },
    {
        "id": "p2",
        "name": "Luis Ramírez",
        "position": "FW",
        "ability": 88,
        "potential": 90,
        "wage_cents": 3400000,
        "years_remaining": 3,
    },
]

TRANSFERS = [
    {
        "id": "t1",
        "player_id": "p2",
        "player_name": "Luis Ramírez",
        "from_club_id": "c9",
        "from_club_name": "Real Volcán",
        "to_club_id": "c1",
        "to_club_name": "Atlético Cañón",
        "fee_cents": 1500000000,
    }
]


def respond(name, args):
    if name == "system.ping":
        return {"pong": True}
    if name == "world.list":
        return {"worlds": WORLDS}
    if name == "season.list":
        return {"seasons": SEASONS}
    if name == "league.table":
        return {"rows": TABLE}
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return {
            "club": {
                "id": club_id,
                "name": CLUBS.get(club_id, "Unknown"),
                "stadium": "Estadio Demo",
            },
            "players": PLAYERS,
        }
    if name == "transfers.list":
        return {"transfers": TRANSFERS}
    if name == "season.summary":
        return {
            "season": {"id": "s1", "name": "2026-27"},
            "champion": {"id": "c9", "name": "Real Volcán"},
            "matches_played": 153,
            "total_goals": 412,
            "counts": {"clubs": 18, "players": 360},
        }
    return {}


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AH",
        "type": "response",
        "body": {
            "reply_to": envelope["id"],
            "ok": True,
            "result": result,
        },
    }
    print(json.dumps(response), flush=True)
"""

FAKE_ERROR_SERVER = """
import json
import sys

for line in sys.stdin:
    envelope = json.loads(line)
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AI",
        "type": "response",
        "body": {
            "reply_to": envelope["id"],
            "ok": False,
            "error": {"code": "unavailable", "message": "database is down"},
        },
    }
    print(json.dumps(response), flush=True)
"""
