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

BRACKET = {
    "champion": "Real Volcán",
    "rounds": [
        {
            "name": "Quarter-finals",
            "ties": [
                {
                    "home": "Real Volcán",
                    "away": "Deportivo Nopal",
                    "legs": [
                        {"home_goals": 2, "away_goals": 0},
                        {"home_goals": 1, "away_goals": 0},
                    ],
                    "aggregate": {"home": 3, "away": 0},
                    "penalties": None,
                    "winner": "Real Volcán",
                    "decided_by": "aggregate",
                },
                {
                    "home": "Atlético Cañón",
                    "away": "Tigres del Norte",
                    "legs": [
                        {"home_goals": 1, "away_goals": 1},
                        {"home_goals": 1, "away_goals": 1},
                    ],
                    "aggregate": {"home": 2, "away": 2},
                    "penalties": {"home": 4, "away": 3},
                    "winner": "Atlético Cañón",
                    "decided_by": "penalties",
                },
            ],
        },
        {
            "name": "Semi-finals",
            "ties": [
                {
                    "home": "Real Volcán",
                    "away": "Atlético Cañón",
                    "legs": [
                        {"home_goals": 1, "away_goals": 0},
                        {"home_goals": 0, "away_goals": 1},
                    ],
                    "aggregate": {"home": 1, "away": 1},
                    "penalties": {"home": 5, "away": 4},
                    "winner": "Real Volcán",
                    "decided_by": "penalties",
                }
            ],
        },
        {
            "name": "Final",
            "ties": [
                {
                    "home": "Real Volcán",
                    "away": "Aguilas",
                    "legs": [
                        {"home_goals": 2, "away_goals": 0},
                        {"home_goals": 1, "away_goals": 1},
                    ],
                    "aggregate": {"home": 3, "away": 1},
                    "penalties": None,
                    "winner": "Real Volcán",
                    "decided_by": "aggregate",
                }
            ],
        },
    ],
}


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
    if name == "liguilla.bracket":
        if MODE == "garbage":
            return {"bracket": {"champion": 123, "rounds": "nope"}}
        return {
            "world_id": args.get("world_id", "w1"),
            "season_id": args.get("season_id", "s1"),
            "bracket": BRACKET,
            "digest": "4f2c1a9b7e3d5068",
            "created_at": "2026-06-01T12:00:00Z",
        }
    return {}


MODE = sys.argv[1] if len(sys.argv) > 1 else "bracket"


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    name = body["name"]
    if name == "liguilla.bracket" and MODE == "not_found":
        response = {
            "protocol": 0,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AH",
            "type": "response",
            "body": {
                "reply_to": envelope["id"],
                "ok": False,
                "error": {
                    "code": "not_found",
                    "message": "season has no bracket",
                },
            },
        }
    else:
        result = respond(name, body.get("args", {}))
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

FAKE_MULTIPLAYER_SERVER = """
import json
import sys

WORLDS = [
    {
        "id": "w1",
        "name": "Liga MX",
        "status": "lobby",
        "created_at": "2026-12-10T00:00:00Z",
    },
    {
        "id": "w2",
        "name": "Copa MX",
        "status": "lobby",
        "created_at": "2026-12-10T00:00:00Z",
    },
]

SESSIONS = {}

SEATS = {
    "w1": [
        {
            "world_id": "w1",
            "club_id": "c1",
            "status": "open",
            "manager_session_id": None,
            "claimed_at": None,
            "version": 1,
        },
        {
            "world_id": "w1",
            "club_id": "c2",
            "status": "human",
            "manager_session_id": "s-other",
            "claimed_at": "2026-12-10T00:00:00Z",
            "version": 2,
        },
    ],
    "w2": [
        {
            "world_id": "w2",
            "club_id": "c9",
            "status": "open",
            "manager_session_id": None,
            "claimed_at": None,
            "version": 1,
        },
    ],
}

LEASES = {}
INVITES = []


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def ok(result):
    return {"ok": True, "result": result}


def session_for(token):
    return SESSIONS.get(token)


def respond(name, args):
    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok({"worlds": WORLDS})
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        session_id = "s-" + display.lower().replace(" ", "-")
        token = "tok-" + session_id
        SESSIONS[token] = {"session_id": session_id, "display_name": display}
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": {
                    "id": "a-" + session_id,
                    "display_name": display,
                },
            }
        )
    if name == "session.resume":
        session = session_for(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        return ok(
            {
                "session_id": session["session_id"],
                "created_at": "2026-12-10T00:00:00Z",
                "expires_at": "2026-12-11T00:00:00Z",
                "account": {
                    "id": "a-" + session["session_id"],
                    "display_name": session["display_name"],
                },
            }
        )
    if name == "session.revoke":
        token = args.get("token")
        if token not in SESSIONS:
            return error("unauthorized", "invalid session token")
        SESSIONS.pop(token)
        return ok({"revoked": True})
    if name == "world.seats":
        world_id = args.get("world_id")
        if world_id not in SEATS:
            return error("not_found", "world not found")
        return ok({"world_id": world_id, "seats": SEATS[world_id]})
    if name == "clubs.claim":
        session = session_for(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        club_id = args.get("club_id")
        seats = SEATS.get(world_id)
        if seats is None:
            return error("not_found", "world not found")
        seat = next((s for s in seats if s["club_id"] == club_id), None)
        if seat is None:
            return error("not_found", "seat not found")
        expected = args.get("expected_version")
        if seat["status"] == "human" or expected != seat["version"]:
            return error(
                "conflict",
                "seat is already claimed or changed",
                {
                    "world_id": world_id,
                    "club_id": club_id,
                    "current_version": seat["version"],
                    "current_status": seat["status"],
                    "manager_session_id": seat["manager_session_id"],
                },
            )
        seat["status"] = "human"
        seat["manager_session_id"] = session["session_id"]
        seat["claimed_at"] = "2026-12-10T00:00:00Z"
        seat["version"] = seat["version"] + 1
        return ok({"world_id": world_id, "seat": seat})
    if name in ("host.acquire", "host.renew", "host.release"):
        session = session_for(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = LEASES.get(world_id)
        if name == "host.acquire":
            if (
                lease is not None
                and lease["owner_session_id"] != session["session_id"]
            ):
                return error(
                    "lease_held",
                    "world lease is held by another session",
                    {
                        "world_id": world_id,
                        "owner_session_id": lease["owner_session_id"],
                        "epoch": lease["epoch"],
                        "expires_at": lease["expires_at"],
                    },
                )
            epoch = 1 if lease is None else lease["epoch"] + 1
            LEASES[world_id] = {
                "world_id": world_id,
                "owner_session_id": session["session_id"],
                "epoch": epoch,
                "expires_at": "2026-12-10T00:00:30Z",
            }
            return ok(LEASES[world_id])
        if lease is None:
            return error("not_found", "world lease not found")
        if lease["owner_session_id"] != session["session_id"]:
            return error(
                "lease_held",
                "world lease is held by another session",
                {
                    "world_id": world_id,
                    "owner_session_id": lease["owner_session_id"],
                    "epoch": lease["epoch"],
                    "expires_at": lease["expires_at"],
                },
            )
        if name == "host.renew":
            lease["expires_at"] = "2026-12-10T00:01:00Z"
            return ok(lease)
        LEASES.pop(world_id)
        return ok({"released": True})
    if name == "session.invite":
        session = session_for(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = LEASES.get(world_id)
        if lease is None or lease["owner_session_id"] != session["session_id"]:
            return error("unauthorized", "host lease required")
        invite = {
            "id": "i1",
            "world_id": world_id,
            "role": "manager",
            "max_uses": 1,
            "uses": 0,
            "expires_at": "2026-12-11T00:00:00Z",
            "created_at": "2026-12-10T00:00:00Z",
        }
        INVITES.append(invite)
        return ok({"code": "invite-code-1", "invite": invite})
    if name == "world.invites":
        return ok({"world_id": args.get("world_id"), "invites": INVITES})
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AZ",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""

