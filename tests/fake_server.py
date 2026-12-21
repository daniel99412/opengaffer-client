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
import os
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

AWARDS = {
    "top_scorers": [
        {
            "player_id": "p2",
            "player_name": "Luis Ramírez",
            "club_id": "c9",
            "club_name": "Real Volcán",
            "goals": 27,
        },
        {
            "player_id": "p1",
            "player_name": "Juan Pérez",
            "club_id": "c1",
            "club_name": "Atlético Cañón",
            "goals": 19,
        },
    ],
    "top_assists": [
        {
            "player_id": "p7",
            "player_name": "Ana Keeper",
            "club_id": "c9",
            "club_name": "Real Volcán",
            "assists": 14,
        }
    ],
    "mvp": {
        "player_id": "p2",
        "player_name": "Luis Ramírez",
        "club_id": "c9",
        "club_name": "Real Volcán",
        "goals": 27,
        "assists": 9,
        "score": 148.5,
    },
}

PLAYERS = [
    {
        "id": "p1",
        "name": "Juan Pérez",
        "position": "GK",
        "ability": 80,
        "potential": 85,
        "wage_cents": 1200000,
        "years_remaining": 2,
        "injured_matches": 3,
        "banned_matches": 0,
    },
    {
        "id": "p2",
        "name": "Luis Ramírez",
        "position": "FW",
        "ability": 88,
        "potential": 90,
        "wage_cents": 3400000,
        "years_remaining": 3,
        "injured_matches": 0,
        "banned_matches": 1,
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

FINANCES = {
    "world_id": "w1",
    "club_id": "c1",
    "season_id": "s1",
    "budget_cents": 26095438236,
    "wage_budget_cents": 57800000000,
    "annual_wage_cents": 101588800000,
    "entries": [
        {
            "id": "e1",
            "entry_kind": "wages",
            "amount_cents": -5975811764,
            "fixture_id": None,
            "description": "Wages (round 3)",
            "created_at": "2026-12-11T13:22:49Z",
        },
        {
            "id": "e2",
            "entry_kind": "matchday",
            "amount_cents": 1365000000,
            "fixture_id": "f1",
            "description": "Away gate (round 3): at Rayos del Norte",
            "created_at": "2026-12-11T13:22:49Z",
        },
    ],
    "totals": {
        "matchday": 1365000000,
        "wages": -5975811764,
        "transfer": 0,
        "prize": 0,
        "other": 0,
        "net": -4610811764,
    },
}

MATCH_REPORT = {
    "world_id": "w1",
    "fixture_id": "f1",
    "round": 1,
    "leg": 1,
    "home_club_id": "c9",
    "home_club_name": "Real Volcán",
    "away_club_id": "c1",
    "away_club_name": "Atlético Cañón",
    "home_goals": 2,
    "away_goals": 1,
    "digest": "a1b2c3d4e5f60718" * 4,
    "report": {
        "stats": {
            "home": {
                "possession": 55,
                "shots": 12,
                "shots_on_target": 6,
                "corners": 5,
                "fouls": 9,
            },
            "away": {
                "possession": 45,
                "shots": 8,
                "shots_on_target": 3,
                "corners": 2,
                "fouls": 11,
            },
        },
        "assists": [
            {
                "player_id": "p7",
                "player_name": "Ana Keeper",
                "team": "Real Volcán",
                "minute": 12,
            },
            {
                "player_id": "p8",
                "player_name": "Mateo Sol",
                "team": "Real Volcán",
                "minute": 81,
            },
        ],
        "events": [
            {
                "minute": 12,
                "kind": "goal",
                "team": "Real Volcán",
                "player": "p2",
                "player_name": "Luis Ramírez",
                "detail": "right foot",
            },
            {
                "minute": 34,
                "kind": "yellow_card",
                "team": "Atlético Cañón",
                "player": "p1",
                "player_name": "Juan Pérez",
                "detail": "tactical foul",
            },
            {
                "minute": 45,
                "kind": "half_time",
                "team": "",
                "player": "",
                "player_name": "",
                "detail": "Real Volcán 1-0 Atlético Cañón",
            },
            {
                "minute": 45,
                "kind": "injury",
                "team": "Real Volcán",
                "player": "p9",
                "player_name": "Ana Keeper",
                "detail": "knock",
            },
            {
                "minute": 58,
                "kind": "goal",
                "team": "Atlético Cañón",
                "player": "p1",
                "player_name": "Juan Pérez",
                "detail": "penalty",
            },
            {
                "minute": 77,
                "kind": "red_card",
                "team": "Atlético Cañón",
                "player": "p4",
                "player_name": "Diego Cruz",
                "detail": "second yellow",
            },
            {
                "minute": 81,
                "kind": "goal",
                "team": "Real Volcán",
                "player": "p2",
                "player_name": "Luis Ramírez",
                "detail": "header",
            },
            {
                "minute": 90,
                "kind": "full_time",
                "team": "",
                "player": "",
                "player_name": "",
                "detail": "Real Volcán 2-1 Atlético Cañón",
            },
        ],
        "home_scorers": ["Luis Ramírez"],
        "away_scorers": ["Juan Pérez"],
        "injuries": [
            {
                "player": "Ana Keeper",
                "minute": 45,
                "detail": "knock",
            }
        ],
        "cards": [
            {
                "player": "Juan Pérez",
                "minute": 34,
                "kind": "yellow_card",
            },
            {
                "player": "Diego Cruz",
                "minute": 77,
                "kind": "red_card",
            },
        ],
        "trace_hash": "deadbeefcafebabe",
    },
}

FIXTURES = [
    {
        "fixture_id": "f1",
        "season_id": "s1",
        "round": 1,
        "leg": 1,
        "match_date": "2026-08-08",
        "status": "played",
        "home_club_id": "c1",
        "home_club_name": "Atlético Cañón",
        "away_club_id": "c2",
        "away_club_name": "Deportivo Nopal",
        "home_goals": 2,
        "away_goals": 1,
        "played": True,
    },
    {
        "fixture_id": "f2",
        "season_id": "s1",
        "round": 2,
        "leg": 1,
        "match_date": "2026-08-15",
        "status": "played",
        "home_club_id": "c2",
        "home_club_name": "Deportivo Nopal",
        "away_club_id": "c1",
        "away_club_name": "Atlético Cañón",
        "home_goals": 0,
        "away_goals": 1,
        "played": True,
    },
    {
        "fixture_id": "f3",
        "season_id": "s1",
        "round": 3,
        "leg": 1,
        "match_date": "2026-08-22",
        "status": "scheduled",
        "home_club_id": "c1",
        "home_club_name": "Atlético Cañón",
        "away_club_id": "c9",
        "away_club_name": "Real Volcán",
        "home_goals": None,
        "away_goals": None,
        "played": False,
    },
    {
        "fixture_id": "f5",
        "season_id": "s1",
        "round": 3,
        "leg": 1,
        "match_date": "2026-08-22",
        "status": "scheduled",
        "home_club_id": "c2",
        "home_club_name": "Deportivo Nopal",
        "away_club_id": "c9",
        "away_club_name": "Real Volcán",
        "home_goals": None,
        "away_goals": None,
        "played": False,
    },
    {
        "fixture_id": "f4",
        "season_id": "s1",
        "round": 4,
        "leg": 1,
        "match_date": "2026-08-29",
        "status": "scheduled",
        "home_club_id": "c9",
        "home_club_name": "Real Volcán",
        "away_club_id": "c1",
        "away_club_name": "Atlético Cañón",
        "home_goals": None,
        "away_goals": None,
        "played": False,
    },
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


FORMATIONS = ("4-4-2", "4-3-3", "3-5-2", "4-2-3-1", "5-3-2")
MENTALITIES = ("defensive", "balanced", "attacking")


def respond_error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"error": inner}


def make_squad(club_id):
    positions = [
        "GK", "DF", "DF", "DF", "DF",
        "MF", "MF", "MF", "MF", "FW", "FW",
        "GK", "DF", "MF", "MF", "FW",
    ]
    rows = []
    for index, position in enumerate(positions, start=1):
        name = (
            "Juan Pérez"
            if club_id == "c1" and index == 1
            else club_id.upper() + " Player " + str(index)
        )
        rows.append(
            {
                "player_id": club_id + "-p" + str(index),
                "player_name": name,
                "position": position,
                "ability": max(50, 84 - index),
            }
        )
    return rows


SQUADS = {club_id: make_squad(club_id) for club_id in ("c1", "c2", "c9")}


def find_fixture(fixture_id):
    return next(
        (row for row in FIXTURES if row["fixture_id"] == fixture_id), None
    )


def _empty_state_file():
    return {"matches": {}}


def _load_state_file():
    if not STATE_PATH:
        return _empty_state_file()
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            data.setdefault("matches", {})
            return data
    except (OSError, ValueError):
        pass
    return _empty_state_file()


def _save_state_file(data):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    os.replace(temp, STATE_PATH)


def get_match(fixture_id):
    if STATE_PATH:
        return _load_state_file()["matches"].get(fixture_id)
    return MATCH_STATE.get(fixture_id)


def set_match(fixture_id, match):
    if STATE_PATH:
        data = _load_state_file()
        data["matches"][fixture_id] = match
        _save_state_file(data)
    else:
        MATCH_STATE[fixture_id] = match


TOKEN_SIDES = {"tok-home": "home", "tok-away": "away"}


def side_for_fixture(fixture, token):
    if token in TOKEN_SIDES:
        return TOKEN_SIDES[token]
    if MODE == "away":
        if fixture["away_club_id"] == USER_CLUB:
            return "away"
        if fixture["home_club_id"] == USER_CLUB:
            return "home"
    if fixture["home_club_id"] == "c1":
        return "home"
    if fixture["away_club_id"] == "c1":
        return "away"
    if fixture["home_club_id"] == USER_CLUB:
        return "home"
    if fixture["away_club_id"] == USER_CLUB:
        return "away"
    return "home"


def side_for_match(match, token):
    state = match["state"]
    if token in TOKEN_SIDES:
        return TOKEN_SIDES[token]
    if MODE == "away":
        if state["away_club_id"] == USER_CLUB:
            return "away"
        if state["home_club_id"] == USER_CLUB:
            return "home"
    if state["home_club_id"] == "c1":
        return "home"
    if state["away_club_id"] == "c1":
        return "away"
    return "home"


def allowed_club(fixture, token):
    if token in TOKEN_SIDES:
        if token == "tok-away":
            return fixture["away_club_id"]
        return fixture["home_club_id"]
    return USER_CLUB


def build_match_state(fixture, side="home"):
    home = fixture["home_club_id"]
    away = fixture["away_club_id"]
    home_lineup = [dict(row) for row in SQUADS.get(home, SQUADS["c9"])[:11]]
    away_lineup = [dict(row) for row in SQUADS.get(away, SQUADS["c9"])[:11]]
    controlled_club = home if side == "home" else away
    bench = [dict(row) for row in SQUADS.get(controlled_club, SQUADS["c9"])[11:]]
    return {
        "world_id": "w1",
        "fixture_id": fixture["fixture_id"],
        "status": "in_play",
        "minute": 0,
        "home_club_id": home,
        "home_club_name": fixture["home_club_name"],
        "away_club_id": away,
        "away_club_name": fixture["away_club_name"],
        "home_goals": 0,
        "away_goals": 0,
        "events": [],
        "new_events": [],
        "home_lineup": home_lineup,
        "away_lineup": away_lineup,
        "bench": bench,
        "subs_left": 3,
        "booked": [],
        "injured": [],
        "formation": "4-4-2",
        "mentality": "balanced",
    }


def build_match(fixture, side="home"):
    base = build_match_state(fixture, side)
    home = fixture["home_club_id"]
    away = fixture["away_club_id"]
    home_side = {
        "club_id": home,
        "bench": [dict(row) for row in SQUADS.get(home, SQUADS["c9"])[11:]],
        "subs_left": 3,
        "subs_used": 0,
        "formation": "4-4-2",
        "mentality": "balanced",
    }
    away_side = {
        "club_id": away,
        "bench": [dict(row) for row in SQUADS.get(away, SQUADS["c9"])[11:]],
        "subs_left": 3,
        "subs_used": 0,
        "formation": "4-3-3" if MODE == "away" else "4-4-2",
        "mentality": "attacking" if MODE == "away" else "balanced",
    }
    return {
        "state": base,
        "lineups": {
            "home_lineup": [dict(row) for row in base["home_lineup"]],
            "away_lineup": [dict(row) for row in base["away_lineup"]],
        },
        "sides": {"home": home_side, "away": away_side},
        "minute": 0,
        "home_goals": 0,
        "away_goals": 0,
        "events": [],
        "booked": [],
        "injured": [],
        "matchday_finished": MODE == "matchday_finished",
    }


def advance_match_to(match, target):
    home_name = match["state"]["home_club_name"]
    for event in match_script(match):
        if event["minute"] > target:
            continue
        if event in match["events"]:
            continue
        match["events"].append(event)
        if event["kind"] == "goal":
            if event["team"] == home_name:
                match["home_goals"] += 1
            else:
                match["away_goals"] += 1
        elif event["kind"] in ("yellow_card", "red_card"):
            match["booked"].append(event["player"])
        elif event["kind"] == "injury":
            match["injured"].append(event["player"])
    match["minute"] = target
    match["state"]["minute"] = target
    return match


def match_script(match):
    # A deterministic event stream for the fake live match.
    home_name = match["state"]["home_club_name"]
    away_name = match["state"]["away_club_name"]
    home = match["state"]["home_lineup"]
    away = match["state"]["away_lineup"]
    return [
        {
            "minute": 12,
            "kind": "goal",
            "team": home_name,
            "player": home[9]["player_id"],
            "player_name": home[9]["player_name"],
            "detail": "right foot",
        },
        {
            "minute": 34,
            "kind": "yellow_card",
            "team": away_name,
            "player": away[4]["player_id"],
            "player_name": away[4]["player_name"],
            "detail": "tactical foul",
        },
        {
            "minute": 41,
            "kind": "injury",
            "team": home_name,
            "player": home[6]["player_id"],
            "player_name": home[6]["player_name"],
            "detail": "knock",
        },
        {
            "minute": 45,
            "kind": "half_time",
            "team": "",
            "player": "",
            "player_name": "",
            "detail": home_name + " 1-0 " + away_name,
        },
        {
            "minute": 62,
            "kind": "goal",
            "team": away_name,
            "player": away[9]["player_id"],
            "player_name": away[9]["player_name"],
            "detail": "counter-attack",
        },
        {
            "minute": 70,
            "kind": "red_card",
            "team": away_name,
            "player": away[3]["player_id"],
            "player_name": away[3]["player_name"],
            "detail": "second yellow",
        },
        {
            "minute": 78,
            "kind": "goal",
            "team": home_name,
            "player": home[10]["player_id"],
            "player_name": home[10]["player_name"],
            "detail": "header",
        },
        {
            "minute": 90,
            "kind": "full_time",
            "team": "",
            "player": "",
            "player_name": "",
            "detail": home_name + " 2-1 " + away_name,
        },
    ]


def _role_for(position):
    pos = str(position or "").strip().upper()
    if pos.startswith("GK") or pos == "G":
        return "gk"
    if pos.startswith("DF") or pos.startswith("D"):
        return "def"
    if pos.startswith("MF") or pos.startswith("M"):
        return "mid"
    if pos.startswith("FW") or pos.startswith("F"):
        return "fwd"
    return "mid"


def build_pitch(match):
    minute = int(match["minute"])
    players = []
    for team, key in (("home", "home_lineup"), ("away", "away_lineup")):
        rows = match["lineups"][key]
        role_counts = {}
        for row in rows:
            role = _role_for(row.get("position"))
            role_counts[role] = role_counts.get(role, 0) + 1
        role_index = {}
        for row in rows:
            role = _role_for(row.get("position"))
            idx = role_index.get(role, 0)
            role_index[role] = idx + 1
            count = role_counts.get(role, 1)
            base = {"gk": 6.0, "def": 22.0, "mid": 46.0, "fwd": 70.0}.get(
                role, 46.0
            )
            if team == "away":
                base = 100.0 - base
            wave = 6.0 * ((minute + idx * 2) % 7) / 6.0
            x = base + wave if team == "home" else base - wave
            y = 10.0 + (idx + 1) * 80.0 / (count + 1)
            y += 3.0 * ((minute + idx) % 3 - 1)
            x = max(2.0, min(98.0, x))
            y = max(4.0, min(96.0, y))
            players.append(
                {
                    "player_id": row.get("player_id", ""),
                    "team": team,
                    "x": round(x, 1),
                    "y": round(y, 1),
                    "role": role,
                }
            )
    possession = "home" if (minute // 2) % 2 == 0 else "away"
    ball_x = 50.0 + 22.0 * (((minute % 10) / 10.0) * 2.0 - 1.0)
    ball_y = 50.0 + 25.0 * ((((minute * 3) % 10) / 10.0) * 2.0 - 1.0)
    if possession == "away":
        ball_x = 100.0 - ball_x
    return {
        "minute": minute,
        "ball": {
            "x": round(max(2.0, min(98.0, ball_x)), 1),
            "y": round(max(2.0, min(98.0, ball_y)), 1),
        },
        "possession": possession,
        "players": players,
    }


def match_payload(match, new_events, status, side="home", matchday_finished=None):
    lineups = match["lineups"]
    state = match["state"]
    sides = match["sides"]
    if side not in ("home", "away"):
        side = "home"
    acting = sides[side]
    payload = {
        "world_id": "w1",
        "fixture_id": state["fixture_id"],
        "status": status,
        "minute": match["minute"],
        "home_club_id": state["home_club_id"],
        "home_club_name": state["home_club_name"],
        "away_club_id": state["away_club_id"],
        "away_club_name": state["away_club_name"],
        "home_goals": match["home_goals"],
        "away_goals": match["away_goals"],
        "events": [dict(event) for event in match["events"]],
        "new_events": [dict(event) for event in new_events],
        "home_lineup": [dict(row) for row in lineups["home_lineup"]],
        "away_lineup": [dict(row) for row in lineups["away_lineup"]],
        "bench": [dict(row) for row in acting["bench"]],
        "subs_left": acting["subs_left"],
        "subs_used": acting["subs_used"],
        "booked": list(match["booked"]),
        "injured": list(match["injured"]),
        "formation": acting["formation"],
        "mentality": acting["mentality"],
        "controlled_side": side,
        "controlled_club_id": acting["club_id"],
        "home_formation": sides["home"]["formation"],
        "away_formation": sides["away"]["formation"],
        "home_mentality": sides["home"]["mentality"],
        "away_mentality": sides["away"]["mentality"],
        "pitch": build_pitch(match),
    }
    if status == "finished":
        finished = (
            bool(match.get("matchday_finished"))
            if matchday_finished is None
            else bool(matchday_finished)
        )
        if finished:
            payload["matchday_finished"] = True
        payload["report"] = {
            "stats": {
                "home": {
                    "possession": 54,
                    "shots": 12,
                    "shots_on_target": 6,
                    "corners": 4,
                    "fouls": 10,
                },
                "away": {
                    "possession": 46,
                    "shots": 8,
                    "shots_on_target": 3,
                    "corners": 2,
                    "fouls": 12,
                },
            },
            "events": [dict(event) for event in match["events"]],
            "home_scorers": [
                event["player_name"]
                for event in match["events"]
                if event["kind"] == "goal"
                and event["team"] == state["home_club_name"]
            ],
            "away_scorers": [
                event["player_name"]
                for event in match["events"]
                if event["kind"] == "goal"
                and event["team"] == state["away_club_name"]
            ],
            "injuries": [
                {
                    "player": event["player_name"],
                    "minute": event["minute"],
                    "detail": event["detail"],
                }
                for event in match["events"]
                if event["kind"] == "injury"
            ],
            "cards": [
                {
                    "player": event["player_name"],
                    "minute": event["minute"],
                    "kind": event["kind"],
                }
                for event in match["events"]
                if event["kind"] in ("yellow_card", "red_card")
            ],
            "trace_hash": "feedfacecafebeef",
        }
    return payload


def respond(name, args):
    if name == "system.ping":
        return {"pong": True}
    if name in ("session.create", "session.resume"):
        if name == "session.resume" and not args.get("token"):
            return respond_error("unauthorized", "invalid session token")
        display = str(args.get("display_name") or "Live Manager")
        return {
            "session_id": "s-live",
            "token": args.get("token") or "tok-live",
            "expires_at": "2026-12-11T00:00:00Z",
            "created_at": "2026-12-10T00:00:00Z",
            "account": {"id": "a-live", "display_name": display},
        }
    if name == "session.revoke":
        return {"revoked": True}
    if name == "world.list":
        return {"worlds": WORLDS}
    if name == "season.list":
        return {"seasons": SEASONS}
    if name == "league.table":
        if MODE == "no_clubs":
            return {"rows": []}
        if MODE in {"events", "events_double"} and EVENT_EMITTED:
            return {
                "rows": [
                    {**row, "played": row["played"] + 1}
                    for row in TABLE
                ]
            }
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
    if name == "clubs.finances":
        result = dict(FINANCES)
        result["world_id"] = args.get("world_id", "w1")
        result["club_id"] = args.get("club_id", "c1")
        result["season_id"] = args.get("season_id") or "s1"
        if MODE == "empty_ledger":
            result["entries"] = []
            result["totals"] = {
                "matchday": 0,
                "wages": 0,
                "transfer": 0,
                "prize": 0,
                "other": 0,
                "net": 0,
            }
        return result
    if name == "season.summary":
        if MODE == "no_clubs":
            return {
                "season": {"id": "s1", "name": "2026-27"},
                "champion": None,
                "matches_played": 0,
                "total_goals": 0,
                "counts": {"clubs": 0, "players": 0},
            }
        return {
            "season": {"id": "s1", "name": "2026-27"},
            "champion": {"id": "c9", "name": "Real Volcán"},
            "matches_played": 153,
            "total_goals": 412,
            "counts": {"clubs": 18, "players": 360},
            "awards": AWARDS,
        }
    if name == "clubs.board":
        club_id = args.get("club_id", "c1")
        if MODE == "board_null":
            objective = None
        else:
            status = {
                "board_met": "met",
                "board_failed": "failed",
            }.get(MODE, "pending")
            objective = {
                "expectation": "title",
                "target_position": 1,
                "confidence": 60,
                "status": status,
                "updated_at": "2026-12-11T00:00:00Z",
            }
        return {
            "world_id": args.get("world_id", "w1"),
            "club_id": club_id,
            "club_name": CLUBS.get(club_id, "Unknown"),
            "season_id": args.get("season_id") or "s1",
            "objective": objective,
            "history": [],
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
    if name == "matches.report":
        report = dict(MATCH_REPORT)
        report["world_id"] = args.get("world_id", "w1")
        report["fixture_id"] = args.get("fixture_id", "f1")
        return report
    if name == "fixtures.list":
        if MODE == "fixtures_empty":
            return {
                "world_id": args.get("world_id", "w1"),
                "season_id": args.get("season_id") or "s1",
                "fixtures": [],
            }
        club_id = args.get("club_id")
        status = args.get("status", "all")
        rows = []
        for row in FIXTURES:
            if club_id and club_id not in (
                row["home_club_id"],
                row["away_club_id"],
            ):
                continue
            item = dict(row)
            item["live"] = bool(row.get("live", False))
            rows.append(item)
        if status in ("scheduled", "played"):
            rows = [row for row in rows if row["status"] == status]
        return {
            "world_id": args.get("world_id", "w1"),
            "season_id": args.get("season_id") or "s1",
            "fixtures": rows,
        }
    if name == "match.start":
        token = args.get("token")
        if not token:
            return respond_error("unauthorized", "invalid session token")
        fixture = find_fixture(args.get("fixture_id"))
        if fixture is None:
            return respond_error("not_found", "fixture not found")
        if fixture.get("played"):
            return respond_error("conflict", "fixture is already played")
        club = allowed_club(fixture, token)
        if club not in (
            fixture["home_club_id"],
            fixture["away_club_id"],
        ):
            return respond_error(
                "not_your_club", "your club is not in this fixture"
            )
        side = side_for_fixture(fixture, token)
        match = build_match(fixture, side)
        set_match(fixture["fixture_id"], match)
        return match_payload(match, [], "in_play", side)
    if name == "match.state":
        token = args.get("token")
        if not token:
            return respond_error("unauthorized", "invalid session token")
        fixture = find_fixture(args.get("fixture_id"))
        if fixture is None:
            return respond_error("not_found", "fixture not found")
        fixture_id = fixture["fixture_id"]
        side = side_for_fixture(fixture, token)
        match = get_match(fixture_id)
        if match is None and MODE == "midmatch" and fixture_id == "f3":
            match = build_match(fixture, side)
            advance_match_to(match, 20)
            set_match(fixture_id, match)
        if match is not None:
            side = side_for_match(match, token)
            status = "finished" if match["minute"] >= 90 else "in_play"
            return match_payload(match, [], status, side)
        if fixture.get("played"):
            report = dict(MATCH_REPORT)
            report["world_id"] = "w1"
            report["fixture_id"] = fixture_id
            report["home_club_id"] = fixture["home_club_id"]
            report["home_club_name"] = fixture["home_club_name"]
            report["away_club_id"] = fixture["away_club_id"]
            report["away_club_name"] = fixture["away_club_name"]
            report["home_goals"] = fixture.get("home_goals") or 0
            report["away_goals"] = fixture.get("away_goals") or 0
            return {
                "world_id": "w1",
                "fixture_id": fixture_id,
                "status": "finished",
                "minute": 90,
                "home_club_id": fixture["home_club_id"],
                "home_club_name": fixture["home_club_name"],
                "away_club_id": fixture["away_club_id"],
                "away_club_name": fixture["away_club_name"],
                "home_goals": fixture.get("home_goals") or 0,
                "away_goals": fixture.get("away_goals") or 0,
                "report": report,
            }
        return {
            "world_id": "w1",
            "fixture_id": fixture_id,
            "status": "scheduled",
            "minute": 0,
            "home_club_id": fixture["home_club_id"],
            "home_club_name": fixture["home_club_name"],
            "away_club_id": fixture["away_club_id"],
            "away_club_name": fixture["away_club_name"],
            "home_goals": 0,
            "away_goals": 0,
        }
    if name == "match.resume":
        token = args.get("token")
        if not token:
            return respond_error("unauthorized", "invalid session token")
        if MODE == "match_lease":
            return respond_error(
                "lease_required",
                "claim a seat or acquire the host lease",
            )
        if MODE == "match_invalid":
            return respond_error(
                "invalid_args", "`formation` is not supported"
            )
        match = get_match(args.get("fixture_id"))
        if match is None:
            return respond_error("conflict", "match has not started")
        side = side_for_match(match, token)
        if (
            MODE == "expected_conflict"
            and not match.get("conflict_done")
        ):
            advance_match_to(match, 30)
            match["conflict_done"] = True
            set_match(args.get("fixture_id"), match)
            return respond_error(
                "conflict",
                "match moved to a new minute",
                {"minute": int(match["minute"])},
            )
        expected = args.get("expected_minute")
        if expected is not None:
            try:
                expected = int(expected)
            except (TypeError, ValueError):
                return respond_error(
                    "invalid_args", "`expected_minute` must be an integer"
                )
            if expected != int(match["minute"]):
                return respond_error(
                    "conflict",
                    "expected minute mismatch",
                    {"minute": int(match["minute"])},
                )
        try:
            minutes = int(args.get("minutes") or 5)
        except (TypeError, ValueError):
            return respond_error(
                "invalid_args", "`minutes` must be an integer"
            )
        if not 1 <= minutes <= 15:
            return respond_error(
                "invalid_args", "`minutes` must be between 1 and 15"
            )
        subs = args.get("substitutions") or []
        if not isinstance(subs, list):
            return respond_error(
                "invalid_args", "`substitutions` must be a list"
            )
        if len(subs) > 3:
            return respond_error(
                "invalid_args", "at most 3 substitutions are allowed"
            )
        acting = match["sides"][side]
        formation = args.get("formation") or acting["formation"]
        if formation not in FORMATIONS:
            return respond_error(
                "invalid_args", "`formation` is not supported"
            )
        mentality = args.get("mentality") or acting["mentality"]
        if mentality not in MENTALITIES:
            return respond_error(
                "invalid_args", "`mentality` is not supported"
            )
        xi_key = side + "_lineup"
        xi = match["lineups"][xi_key]
        xi_ids = {row["player_id"] for row in xi}
        bench_ids = {row["player_id"] for row in acting["bench"]}
        seen_out = set()
        seen_in = set()
        for sub in subs:
            if not isinstance(sub, dict):
                return respond_error(
                    "invalid_args", "bad substitution row"
                )
            out_id = sub.get("out_player_id")
            in_id = sub.get("in_player_id")
            if out_id not in xi_ids or out_id in seen_out:
                return respond_error(
                    "invalid_args", "`out_player_id` is not in the XI"
                )
            if in_id not in bench_ids or in_id in seen_in:
                return respond_error(
                    "invalid_args", "`in_player_id` is not on the bench"
                )
            seen_out.add(out_id)
            seen_in.add(in_id)
        if len(subs) > acting["subs_left"]:
            return respond_error(
                "invalid_args", "no substitutions left"
            )
        for sub in subs:
            out_row = next(
                row
                for row in match["lineups"][xi_key]
                if row["player_id"] == sub["out_player_id"]
            )
            in_row = next(
                row
                for row in acting["bench"]
                if row["player_id"] == sub["in_player_id"]
            )
            match["lineups"][xi_key] = [
                row
                for row in match["lineups"][xi_key]
                if row["player_id"] != sub["out_player_id"]
            ] + [in_row]
            match["state"][xi_key] = [
                dict(row) for row in match["lineups"][xi_key]
            ]
            acting["bench"] = [
                row
                for row in acting["bench"]
                if row["player_id"] != sub["in_player_id"]
            ] + [out_row]
        acting["subs_left"] -= len(subs)
        acting["subs_used"] += len(subs)
        acting["formation"] = formation
        acting["mentality"] = mentality

        start = match["minute"]
        target = min(90, start + minutes)
        included = [
            event
            for event in match_script(match)
            if start < event["minute"] <= target
        ]
        pause_on_events = args.get("pause_on_events", True)
        if isinstance(pause_on_events, str):
            pause_on_events = pause_on_events.strip().lower() not in (
                "0",
                "false",
                "no",
            )
        pause_on_events = bool(pause_on_events)
        pause = next(
            (
                event["minute"]
                for event in included
                if pause_on_events
                and event["kind"] in ("goal", "red_card", "injury")
            ),
            None,
        )
        if pause is not None:
            included = [
                event for event in included if event["minute"] <= pause
            ]
            match["minute"] = pause
        else:
            match["minute"] = target
        match["state"]["minute"] = match["minute"]

        home_name = match["state"]["home_club_name"]
        for event in included:
            match["events"].append(event)
            if event["kind"] == "goal":
                if event["team"] == home_name:
                    match["home_goals"] += 1
                else:
                    match["away_goals"] += 1
            elif event["kind"] in ("yellow_card", "red_card"):
                match["booked"].append(event["player"])
            elif event["kind"] == "injury":
                match["injured"].append(event["player"])

        status = (
            "finished" if match["minute"] >= 90 else "in_play"
        )
        set_match(args.get("fixture_id"), match)
        return match_payload(match, included, status, side)
    if name == "match.simulate":
        token = args.get("token")
        if not token:
            return respond_error("unauthorized", "invalid session token")
        fixture = find_fixture(args.get("fixture_id"))
        if fixture is None:
            return respond_error("not_found", "fixture not found")
        match = get_match(fixture["fixture_id"])
        if match is None:
            return respond_error("conflict", "match has not started")
        side = side_for_match(match, token)
        advance_match_to(match, 90)
        set_match(fixture["fixture_id"], match)
        return match_payload(match, [], "finished", side)
    if name == "test.emit":
        return {"emitted": True}
    if name == "world.events":
        after = int(args.get("after_seq") or 0)
        return {
            "world_id": args.get("world_id", "w1"),
            "latest_seq": EVENT_LOG[-1]["seq"] if EVENT_LOG else 0,
            "events": [event for event in EVENT_LOG if event["seq"] > after],
        }
    return {}


MODE = sys.argv[1] if len(sys.argv) > 1 else "bracket"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""
USER_CLUB = "c9" if MODE == "away" else "c1"
EVENT_LOG = []
MATCH_STATE = {}
EVENT_EMITTED = False
EVENT_MODES = {"events", "events_other", "events_double"}


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    name = body["name"]
    args = body.get("args", {})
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
    elif (
        name == "matches.report"
        and body.get("args", {}).get("fixture_id") == "missing"
    ):
        response = {
            "protocol": 0,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AH",
            "type": "response",
            "body": {
                "reply_to": envelope["id"],
                "ok": False,
                "error": {
                    "code": "not_found",
                    "message": "no played fixture with that id",
                },
            },
        }
    elif (
        name == "clubs.finances"
        and body.get("args", {}).get("club_id") == "missing"
    ):
        response = {
            "protocol": 0,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AH",
            "type": "response",
            "body": {
                "reply_to": envelope["id"],
                "ok": False,
                "error": {
                    "code": "not_found",
                    "message": "no club with that id",
                },
            },
        }
    elif name == "clubs.finances" and MODE == "finances_db_down":
        response = {
            "protocol": 0,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AH",
            "type": "response",
            "body": {
                "reply_to": envelope["id"],
                "ok": False,
                "error": {
                    "code": "database_unavailable",
                    "message": "database is down",
                },
            },
        }
    elif (
        name == "fixtures.list"
        and body.get("args", {}).get("club_id") == "missing"
    ):
        response = {
            "protocol": 0,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AH",
            "type": "response",
            "body": {
                "reply_to": envelope["id"],
                "ok": False,
                "error": {
                    "code": "not_found",
                    "message": "no club with that id",
                },
            },
        }
    elif name == "fixtures.list" and MODE == "fixtures_db_down":
        response = {
            "protocol": 0,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AH",
            "type": "response",
            "body": {
                "reply_to": envelope["id"],
                "ok": False,
                "error": {
                    "code": "database_unavailable",
                    "message": "database is down",
                },
            },
        }
    else:
        result = respond(name, body.get("args", {}))
        if isinstance(result, dict) and result.get("error"):
            response = {
                "protocol": 0,
                "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AH",
                "type": "response",
                "body": {
                    "reply_to": envelope["id"],
                    "ok": False,
                    "error": result["error"],
                },
            }
        else:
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

    if name == "test.emit":
        specs = args.get("events", [])
        for spec in specs if isinstance(specs, list) else []:
            if not isinstance(spec, dict):
                continue
            data = spec.get("data")
            data = dict(data) if isinstance(data, dict) else {}
            mutate = spec.get("mutate")
            fixture_id = data.get("fixture_id")
            if mutate and fixture_id:
                match = get_match(fixture_id)
                if match is not None:
                    if mutate == "update":
                        minute = int(data.get("minute") or match["minute"])
                        advance_match_to(match, minute)
                        if "home_goals" in data:
                            match["home_goals"] = int(data["home_goals"])
                        if "away_goals" in data:
                            match["away_goals"] = int(data["away_goals"])
                    elif mutate == "finish":
                        advance_match_to(match, 90)
                        if "home_goals" in data:
                            match["home_goals"] = int(data["home_goals"])
                        if "away_goals" in data:
                            match["away_goals"] = int(data["away_goals"])
                        if data.get("matchday_finished"):
                            match["matchday_finished"] = True
                    set_match(fixture_id, match)
            seq = len(EVENT_LOG) + 1
            event_name = str(spec.get("name") or "match.updated")
            event = {
                "protocol": 0,
                "id": f"EVENT{seq}",
                "type": "event",
                "body": {
                    "name": event_name,
                    "seq": seq,
                    "world_id": str(spec.get("world_id") or "w1"),
                    "data": data,
                },
            }
            EVENT_LOG.append(
                {
                    "seq": seq,
                    "event_id": event["id"],
                    "name": event_name,
                    "data": data,
                    "created_at": "2026-12-11T00:00:00Z",
                }
            )
            print(json.dumps(event), flush=True)

    if (
        MODE in EVENT_MODES
        and name == "clubs.finances"
        and not EVENT_EMITTED
    ):
        EVENT_EMITTED = True
        world = "w2" if MODE == "events_other" else "w1"
        rounds = [4, 5] if MODE == "events_double" else [7]
        for round_no in rounds:
            seq = len(EVENT_LOG) + 1
            data = {"round": round_no, "results": []}
            event = {
                "protocol": 0,
                "id": f"EVENT{seq}",
                "type": "event",
                "body": {
                    "name": "round.played",
                    "seq": seq,
                    "world_id": world,
                    "data": data,
                },
            }
            EVENT_LOG.append(
                {
                    "seq": seq,
                    "event_id": event["id"],
                    "name": "round.played",
                    "data": data,
                    "created_at": "2026-12-11T00:00:00Z",
                }
            )
            print(json.dumps(event), flush=True)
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

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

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


def default_state():
    return {
        "accounts": {
            "Resumed Player": {
                "id": "a-resumed-player",
                "display_name": "Resumed Player",
                "password": "password123",
            }
        },
        "sessions": {
            "tok-resume": {
                "session_id": "s-resume",
                "display_name": "Resumed Player",
                "account_id": "a-resumed-player",
            }
        },
        "seats": {
            "w1": [
                {
                    "world_id": "w1",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "club_short_name": "Cañón",
                    "status": "open",
                    "manager_session_id": None,
                    "manager_account_id": None,
                    "claimed_at": None,
                    "version": 1,
                },
                {
                    "world_id": "w1",
                    "club_id": "c2",
                    "club_name": "Deportivo Nopal",
                    "club_short_name": "Nopal",
                    "status": "human",
                    "manager_session_id": "s-other",
                    "manager_account_id": "a-other",
                    "claimed_at": "2026-12-10T00:00:00Z",
                    "version": 2,
                },
            ],
            "w2": [
                {
                    "world_id": "w2",
                    "club_id": "c9",
                    "club_name": "Real Volcán",
                    "club_short_name": "Volcán",
                    "status": "open",
                    "manager_session_id": None,
                    "manager_account_id": None,
                    "claimed_at": None,
                    "version": 1,
                },
            ],
        },
        "leases": {},
        "invites": [],
        "session_counts": {},
        "claim_calls": 0,
    }


def load_state():
    base = default_state()
    if not STATE_PATH:
        return base
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return base
    if not isinstance(data, dict):
        return base
    for key, value in base.items():
        data.setdefault(key, value)
    return data


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    import os
    os.replace(temp, STATE_PATH)


STATE = load_state()


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def ok(result):
    return {"ok": True, "result": result}


def slug(display):
    return display.lower().replace(" ", "-")


def account_value(account):
    return {"id": account["id"], "display_name": account["display_name"]}


def new_session(account):
    counts = STATE.setdefault("session_counts", {})
    count = int(counts.get(account["id"], 0))
    counts[account["id"]] = count + 1
    base = "s-" + slug(account["display_name"])
    session_id = base if count == 0 else base + "-" + str(count + 1)
    token = "tok-" + session_id
    STATE["sessions"][token] = {
        "session_id": session_id,
        "display_name": account["display_name"],
        "account_id": account["id"],
    }
    save_state(STATE)
    return session_id, token


def session_for(token):
    return STATE["sessions"].get(token)


def session_account(session):
    accounts = STATE["accounts"]
    for account in accounts.values():
        if account["id"] == session.get("account_id"):
            return account
    return {
        "id": session.get("account_id") or "a-" + slug(session["display_name"]),
        "display_name": session["display_name"],
    }


def respond(name, args):
    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        token = args.get("token")
        session = session_for(token) if token else None
        account_id = session.get("account_id") if session else None
        worlds = []
        for world in WORLDS:
            entry = dict(world)
            clubs = []
            if account_id:
                for seat in STATE["seats"].get(world["id"], []):
                    if (
                        seat.get("status") == "human"
                        and seat.get("manager_account_id") == account_id
                    ):
                        clubs.append(
                            {
                                "club_id": seat["club_id"],
                                "club_name": seat.get("club_name") or "",
                                "club_short_name": seat.get("club_short_name") or "",
                            }
                        )
            entry["your_clubs"] = clubs
            worlds.append(entry)
        return ok({"worlds": worlds})
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        if display in STATE["accounts"]:
            return error("conflict", "display name is already in use")
        account = {
            "id": "a-" + slug(display),
            "display_name": display,
            "password": password,
        }
        STATE["accounts"][display] = account
        session_id, token = new_session(account)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
            }
        )
    if name == "session.login":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        account = STATE["accounts"].get(display)
        if account is None:
            return error("not_found", "no account with that display name")
        if account["password"] != password:
            return error("unauthorized", "wrong password")
        session_id, token = new_session(account)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
            }
        )
    if name == "session.resume":
        session = session_for(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        account = session_account(session)
        return ok(
            {
                "session_id": session["session_id"],
                "created_at": "2026-12-10T00:00:00Z",
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
            }
        )
    if name == "session.revoke":
        token = args.get("token")
        if token not in STATE["sessions"]:
            return error("unauthorized", "invalid session token")
        STATE["sessions"].pop(token)
        save_state(STATE)
        return ok({"revoked": True})
    if name == "world.seats":
        world_id = args.get("world_id")
        if world_id not in STATE["seats"]:
            return error("not_found", "world not found")
        return ok({"world_id": world_id, "seats": STATE["seats"][world_id]})
    if name == "clubs.claim":
        session = session_for(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        club_id = args.get("club_id")
        seats = STATE["seats"].get(world_id)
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
        seat["manager_account_id"] = session.get("account_id")
        seat["claimed_at"] = "2026-12-10T00:00:00Z"
        seat["version"] = seat["version"] + 1
        STATE["claim_calls"] = int(STATE.get("claim_calls", 0)) + 1
        save_state(STATE)
        return ok({"world_id": world_id, "seat": seat})
    if name in ("host.acquire", "host.renew", "host.release"):
        session = session_for(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = STATE["leases"].get(world_id)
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
            STATE["leases"][world_id] = {
                "world_id": world_id,
                "owner_session_id": session["session_id"],
                "epoch": epoch,
                "expires_at": "2026-12-10T00:00:30Z",
            }
            save_state(STATE)
            return ok(STATE["leases"][world_id])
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
            if MODE in ("renew_fail", "renew_lease_held"):
                return error(
                    "lease_held",
                    "world lease is held by another session",
                    {
                        "world_id": world_id,
                        "owner_session_id": "s-other",
                        "epoch": 3,
                        "expires_at": "2026-12-10T00:00:30Z",
                    },
                )
            if MODE in ("renew_unauthorized", "renew_expired"):
                code = "unauthorized" if MODE == "renew_unauthorized" else "expired"
                return error(code, "host lease expired")
            lease["expires_at"] = "2026-12-10T00:01:00Z"
            save_state(STATE)
            return ok(lease)
        STATE["leases"].pop(world_id)
        save_state(STATE)
        return ok({"released": True})
    if name == "session.invite":
        session = session_for(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = STATE["leases"].get(world_id)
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
        STATE["invites"].append(invite)
        save_state(STATE)
        return ok({"code": "invite-code-1", "invite": invite})
    if name == "world.invites":
        return ok({"world_id": args.get("world_id"), "invites": STATE["invites"]})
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


FAKE_ADVANCE_SERVER = """
import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "advance"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

WORLDS = [
    {
        "id": "w1",
        "name": "Live World",
        "status": "lobby",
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
        "status": "running",
        "seed": 7,
        "starts_on": "2026-08-01",
        "ends_on": "2027-05-01",
    }
]

CLUBS = {"c1": "Real Volcán", "c2": "Deportivo Nopal"}

MATCHES = {
    1: [
        {
            "fixture_id": "f1",
            "round": 1,
            "leg": 1,
            "home_club_id": "c1",
            "away_club_id": "c2",
            "home_club_name": "Real Volcán",
            "away_club_name": "Deportivo Nopal",
            "home_goals": 2,
            "away_goals": 1,
            "digest": "a1b2c3d4e5f60718" * 4,
            "home_scorers": ["Luis Ramírez"],
            "away_scorers": ["Juan Pérez"],
        }
    ],
    2: [
        {
            "fixture_id": "f2",
            "round": 2,
            "leg": 1,
            "home_club_id": "c2",
            "away_club_id": "c1",
            "home_club_name": "Deportivo Nopal",
            "away_club_name": "Real Volcán",
            "home_goals": 0,
            "away_goals": 1,
            "digest": "0011223344556677" * 4,
            "home_scorers": [],
            "away_scorers": ["Luis Ramírez"],
        }
    ],
}

FIXTURES = [
    {
        "fixture_id": "f1",
        "season_id": "s1",
        "round": 1,
        "leg": 1,
        "match_date": "2026-08-08",
        "status": "played",
        "home_club_id": "c1",
        "home_club_name": "Real Volcán",
        "away_club_id": "c2",
        "away_club_name": "Deportivo Nopal",
        "home_goals": 2,
        "away_goals": 1,
        "played": True,
        "live": False,
    },
    {
        "fixture_id": "f2",
        "season_id": "s1",
        "round": 2,
        "leg": 1,
        "match_date": "2026-08-15",
        "status": "played",
        "home_club_id": "c2",
        "home_club_name": "Deportivo Nopal",
        "away_club_id": "c1",
        "away_club_name": "Real Volcán",
        "home_goals": 0,
        "away_goals": 1,
        "played": True,
        "live": False,
    },
    {
        "fixture_id": "f3",
        "season_id": "s1",
        "round": 3,
        "leg": 1,
        "match_date": "2026-08-22",
        "status": "scheduled",
        "home_club_id": "c1",
        "home_club_name": "Real Volcán",
        "away_club_id": "c2",
        "away_club_name": "Deportivo Nopal",
        "home_goals": None,
        "away_goals": None,
        "played": False,
        "live": False,
    },
]

ACCOUNTS = {}
SESSIONS = {}
SESSION_COUNTS = {}
LEASES = {}
ACTIVE_MATCHDAY = {"fixture_id": None}
SEATS = {
    "w1": [
        {
            "world_id": "w1",
            "club_id": "c1",
            "club_name": "Real Volcán",
            "club_short_name": "Volcán",
            "status": "open",
            "manager_session_id": None,
            "manager_account_id": None,
            "claimed_at": None,
            "version": 1,
        },
        {
            "world_id": "w1",
            "club_id": "c2",
            "club_name": "Deportivo Nopal",
            "club_short_name": "Nopal",
            "status": "human",
            "manager_session_id": "s-other",
            "manager_account_id": "a-other",
            "claimed_at": "2026-12-10T00:00:00Z",
            "version": 2,
        },
    ]
}


def slug(display):
    return display.lower().replace(" ", "-")


def account_value(account):
    return {"id": account["id"], "display_name": account["display_name"]}


def new_session(account):
    count = int(SESSION_COUNTS.get(account["id"], 0))
    SESSION_COUNTS[account["id"]] = count + 1
    base = "s-" + slug(account["display_name"])
    session_id = base if count == 0 else base + "-" + str(count + 1)
    token = "tok-" + session_id
    SESSIONS[token] = {
        "session_id": session_id,
        "display_name": account["display_name"],
        "account_id": account["id"],
    }
    return session_id, token


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def ok(result):
    return {"ok": True, "result": result}


def load_state():
    if not STATE_PATH:
        return {"round": 0}
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {"round": 0}
    except (OSError, ValueError):
        return {"round": 0}


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temp, STATE_PATH)


def standings(state):
    table = {
        club: {
            "position": 0,
            "club_id": club,
            "club_name": name,
            "played": 0,
            "won": 0,
            "drawn": 0,
            "lost": 0,
            "goals_for": 0,
            "goals_against": 0,
            "goal_difference": 0,
            "points": 0,
        }
        for club, name in CLUBS.items()
    }
    for rnd in range(1, int(state.get("round", 0)) + 1):
        for match in MATCHES.get(rnd, []):
            home = table[match["home_club_id"]]
            away = table[match["away_club_id"]]
            home["played"] += 1
            away["played"] += 1
            home["goals_for"] += match["home_goals"]
            home["goals_against"] += match["away_goals"]
            away["goals_for"] += match["away_goals"]
            away["goals_against"] += match["home_goals"]
            if match["home_goals"] > match["away_goals"]:
                home["won"] += 1
                away["lost"] += 1
                home["points"] += 3
            elif match["home_goals"] < match["away_goals"]:
                away["won"] += 1
                home["lost"] += 1
                away["points"] += 3
            else:
                home["drawn"] += 1
                away["drawn"] += 1
                home["points"] += 1
                away["points"] += 1
    rows = list(table.values())
    for row in rows:
        row["goal_difference"] = row["goals_for"] - row["goals_against"]
    rows.sort(
        key=lambda row: (
            -row["points"],
            -row["goal_difference"],
            -row["goals_for"],
            row["club_id"],
        )
    )
    for index, row in enumerate(rows, start=1):
        row["position"] = index
    return rows


def season_summary(state):
    round_no = int(state.get("round", 0))
    total_goals = 0
    for rnd in range(1, round_no + 1):
        for match in MATCHES.get(rnd, []):
            total_goals += match["home_goals"] + match["away_goals"]
    rows = standings(state)
    return {
        "season": SEASONS[0],
        "champion": rows[0] if rows else None,
        "matches_played": round_no,
        "total_goals": total_goals,
        "counts": {"clubs": len(CLUBS), "players": 2},
    }


def make_lineup(club_id):
    positions = ["GK", "DF", "DF", "DF", "DF", "MF", "MF", "MF", "MF", "FW", "FW"]
    club_name = CLUBS.get(club_id, club_id)
    return [
        {
            "player_id": club_id + "-p" + str(index),
            "player_name": club_name + " " + str(index),
            "position": position,
            "ability": max(50, 84 - index),
        }
        for index, position in enumerate(positions, start=1)
    ]


def make_bench(club_id):
    positions = ["GK", "DF", "MF", "MF", "FW"]
    club_name = CLUBS.get(club_id, club_id)
    return [
        {
            "player_id": club_id + "-b" + str(index),
            "player_name": club_name + " B" + str(index),
            "position": position,
            "ability": max(50, 78 - index),
        }
        for index, position in enumerate(positions, start=1)
    ]


def live_match_payload(fixture, side="home"):
    home = fixture["home_club_id"]
    away = fixture["away_club_id"]
    controlled = home if side == "home" else away
    return {
        "world_id": "w1",
        "fixture_id": fixture["fixture_id"],
        "status": "in_play",
        "minute": 0,
        "home_club_id": home,
        "home_club_name": fixture["home_club_name"],
        "away_club_id": away,
        "away_club_name": fixture["away_club_name"],
        "home_goals": 0,
        "away_goals": 0,
        "events": [],
        "new_events": [],
        "home_lineup": make_lineup(home),
        "away_lineup": make_lineup(away),
        "bench": make_bench(controlled),
        "subs_left": 3,
        "subs_used": 0,
        "booked": [],
        "injured": [],
        "formation": "4-4-2",
        "mentality": "balanced",
        "controlled_side": side,
        "controlled_club_id": controlled,
        "home_formation": "4-4-2",
        "away_formation": "4-4-2",
        "home_mentality": "balanced",
        "away_mentality": "balanced",
    }


def respond(name, args):
    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        token = args.get("token")
        session = SESSIONS.get(token) if token else None
        account_id = session.get("account_id") if session else None
        worlds = []
        for world in WORLDS:
            entry = dict(world)
            clubs = []
            if account_id:
                for seat in SEATS.get(world["id"], []):
                    if (
                        seat.get("status") == "human"
                        and seat.get("manager_account_id") == account_id
                    ):
                        clubs.append(
                            {
                                "club_id": seat["club_id"],
                                "club_name": seat.get("club_name") or "",
                                "club_short_name": seat.get("club_short_name") or "",
                            }
                        )
            entry["your_clubs"] = clubs
            worlds.append(entry)
        return ok({"worlds": worlds})
    if name == "season.list":
        return ok({"seasons": SEASONS})
    if name == "league.table":
        return ok({"world_id": "w1", "season_id": "s1", "rows": standings(load_state())})
    if name == "season.summary":
        return ok(season_summary(load_state()))
    if name == "fixtures.list":
        club_id = args.get("club_id")
        status = args.get("status", "all")
        rows = []
        for row in FIXTURES:
            if club_id and club_id not in (
                row["home_club_id"],
                row["away_club_id"],
            ):
                continue
            item = dict(row)
            item["live"] = (
                ACTIVE_MATCHDAY.get("fixture_id") == row["fixture_id"]
            )
            rows.append(item)
        if status in ("scheduled", "played"):
            rows = [row for row in rows if row["status"] == status]
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "season_id": args.get("season_id") or "s1",
                "fixtures": rows,
            }
        )
    if name == "clubs.finances":
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "club_id": args.get("club_id", "c1"),
                "season_id": args.get("season_id") or "s1",
                "budget_cents": 1000000000,
                "wage_budget_cents": 500000000,
                "annual_wage_cents": 0,
                "entries": [],
                "totals": {
                    "matchday": 0,
                    "wages": 0,
                    "transfer": 0,
                    "prize": 0,
                    "other": 0,
                    "net": 0,
                },
            }
        )
    if name == "world.events":
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "latest_seq": 0,
                "events": [],
            }
        )
    if name == "match.state":
        if not args.get("token"):
            return error("unauthorized", "invalid session token")
        fixture = next(
            (
                row
                for row in FIXTURES
                if row["fixture_id"] == args.get("fixture_id")
            ),
            None,
        )
        if fixture is None:
            return error("not_found", "fixture not found")
        if (
            ACTIVE_MATCHDAY.get("fixture_id")
            and ACTIVE_MATCHDAY.get("fixture_id") == fixture["fixture_id"]
        ):
            return ok(live_match_payload(fixture, "home"))
        if fixture.get("played"):
            return ok(
                {
                    "world_id": "w1",
                    "fixture_id": fixture["fixture_id"],
                    "status": "finished",
                    "home_goals": fixture.get("home_goals") or 0,
                    "away_goals": fixture.get("away_goals") or 0,
                    "report": {
                        "events": [],
                        "home_scorers": [],
                        "away_scorers": [],
                        "injuries": [],
                        "cards": [],
                        "trace_hash": "feedfacecafebeef",
                    },
                }
            )
        return ok(
            {
                "world_id": "w1",
                "fixture_id": fixture["fixture_id"],
                "status": "scheduled",
                "minute": 0,
                "home_club_id": fixture["home_club_id"],
                "home_club_name": fixture["home_club_name"],
                "away_club_id": fixture["away_club_id"],
                "away_club_name": fixture["away_club_name"],
                "home_goals": 0,
                "away_goals": 0,
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": CLUBS.get(club_id, "Unknown"),
                    "stadium": "Estadio Live",
                },
                "players": [],
                "contracts": [],
            }
        )
    if name == "transfers.list":
        return ok({"transfers": []})
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": "w1",
                "season_id": "s1",
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        if display in ACCOUNTS:
            return error("conflict", "display name is already in use")
        account = {
            "id": "a-" + slug(display),
            "display_name": display,
            "password": password,
        }
        ACCOUNTS[display] = account
        session_id, token = new_session(account)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
            }
        )
    if name == "session.login":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        account = ACCOUNTS.get(display)
        if account is None:
            return error("not_found", "no account with that display name")
        if account["password"] != password:
            return error("unauthorized", "wrong password")
        session_id, token = new_session(account)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
            }
        )
    if name == "session.resume":
        session = SESSIONS.get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        account = next(
            (
                row
                for row in ACCOUNTS.values()
                if row["id"] == session.get("account_id")
            ),
            {
                "id": session.get("account_id") or "a-" + session["session_id"],
                "display_name": session["display_name"],
            },
        )
        return ok(
            {
                "session_id": session["session_id"],
                "created_at": "2026-12-10T00:00:00Z",
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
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
        session = SESSIONS.get(args.get("token"))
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
        seat["manager_account_id"] = session.get("account_id")
        seat["claimed_at"] = "2026-12-10T00:00:00Z"
        seat["version"] = seat["version"] + 1
        return ok({"world_id": world_id, "seat": seat})
    if name in ("host.acquire", "host.renew", "host.release"):
        session = SESSIONS.get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = LEASES.get(world_id)
        if name == "host.acquire":
            if MODE == "lease_taken":
                return error(
                    "lease_held",
                    "world lease is held by another session",
                    {
                        "world_id": world_id,
                        "owner_session_id": "s-other",
                        "epoch": 3,
                        "expires_at": "2026-12-10T00:00:30Z",
                    },
                )
            if lease is not None and lease["owner_session_id"] != session["session_id"]:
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
        if lease is None or lease["owner_session_id"] != session["session_id"]:
            return error("unauthorized", "host lease required")
        if name == "host.renew":
            lease["expires_at"] = "2026-12-10T00:01:00Z"
            return ok(lease)
        LEASES.pop(world_id)
        return ok({"released": True})
    if name == "world.matchday":
        session = SESSIONS.get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        season_id = args.get("season_id")
        if MODE == "unauthorized":
            return error("unauthorized", "host lease required")
        if MODE == "lease_held":
            return error(
                "lease_held",
                "world lease is held by another session",
                {
                    "world_id": world_id,
                    "owner_session_id": "s-other",
                    "epoch": 3,
                    "expires_at": "2026-12-10T00:00:30Z",
                },
            )
        if MODE == "season_complete":
            return error("season_complete", "season has no unplayed fixtures")
        if MODE == "conflict":
            return error("conflict", "a matchday is already active")
        if MODE == "not_found":
            return error("not_found", "season not found")
        lease = LEASES.get(world_id)
        if lease is None or lease["owner_session_id"] != session["session_id"]:
            return error("unauthorized", "host lease required")
        if MODE in ("matchday", "matchday_started", "started"):
            ACTIVE_MATCHDAY["fixture_id"] = "f3"
            return ok(
                {
                    "world_id": world_id,
                    "season_id": season_id,
                    "status": "matchday",
                    "round": 3,
                    "live_fixtures": [
                        {
                            "fixture_id": "f3",
                            "home_club_id": "c1",
                            "home_club_name": "Real Volcán",
                            "away_club_id": "c2",
                            "away_club_name": "Deportivo Nopal",
                        }
                    ],
                }
            )
        state = load_state()
        round_no = int(state.get("round", 0)) + 1
        if round_no > len(MATCHES):
            return error("season_complete", "season has no unplayed fixtures")
        state["round"] = round_no
        save_state(state)
        return ok(
            {
                "world_id": world_id,
                "season_id": season_id,
                "status": "completed",
                "round": round_no,
                "results": MATCHES[round_no],
                "standings": standings(state),
            }
        )
    if name == "world.advance":
        session = SESSIONS.get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        season_id = args.get("season_id")
        if MODE == "unauthorized":
            return error("unauthorized", "host lease required")
        if MODE == "lease_held":
            return error(
                "lease_held",
                "world lease is held by another session",
                {
                    "world_id": world_id,
                    "owner_session_id": "s-other",
                    "epoch": 3,
                    "expires_at": "2026-12-10T00:00:30Z",
                },
            )
        if MODE == "season_complete":
            return error("season_complete", "season has no unplayed fixtures")
        lease = LEASES.get(world_id)
        if lease is None or lease["owner_session_id"] != session["session_id"]:
            return error("unauthorized", "host lease required")
        state = load_state()
        round_no = int(state.get("round", 0)) + 1
        if round_no > len(MATCHES):
            return error("season_complete", "season has no unplayed fixtures")
        state["round"] = round_no
        save_state(state)
        return ok(
            {
                "world_id": world_id,
                "season_id": season_id,
                "rounds": [round_no],
                "results": MATCHES[round_no],
                "standings": standings(state),
            }
        )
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


FAKE_SIGN_SERVER = """
import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

CLUBS = {
    "c1": "Atlético Cañón",
    "c2": "Deportivo Nopal",
    "c9": "Real Volcán",
}

BASE_PLAYERS = {
    "p1": {
        "id": "p1",
        "name": "Luis Ramírez",
        "position": "FW",
        "age": 27,
        "ability": 88,
        "potential": 90,
        "wage_cents": 3400000,
        "years_remaining": 3,
        "club_id": "c2",
    },
    "p2": {
        "id": "p2",
        "name": "Mateo Libre",
        "position": "MF",
        "age": 24,
        "ability": 76,
        "potential": 82,
        "wage_cents": 0,
        "years_remaining": 0,
        "club_id": None,
    },
    "p3": {
        "id": "p3",
        "name": "Juan Pérez",
        "position": "GK",
        "age": 30,
        "ability": 80,
        "potential": 81,
        "wage_cents": 1200000,
        "years_remaining": 2,
        "club_id": "c1",
    },
    "p4": {
        "id": "p4",
        "name": "Diego Cruz",
        "position": "DF",
        "age": 26,
        "ability": 78,
        "potential": 80,
        "wage_cents": 800000,
        "years_remaining": 1,
        "club_id": "c1",
    },
}

BASE_BUDGETS = {
    "c1": {
        "club_id": "c1",
        "budget_cents": 50000000000,
        "wage_budget_cents": 20000000000,
    },
    "c2": {
        "club_id": "c2",
        "budget_cents": 5000000000,
        "wage_budget_cents": 10000000000,
    },
    "c9": {
        "club_id": "c9",
        "budget_cents": 25000000000,
        "wage_budget_cents": 15000000000,
    },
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


def default_state():
    return {
        "sessions": {},
        "seats": {
            "w1": [
                {
                    "world_id": "w1",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "club_short_name": "Cañón",
                    "status": "open",
                    "manager_session_id": None,
                    "claimed_at": None,
                    "version": 1,
                },
                {
                    "world_id": "w1",
                    "club_id": "c2",
                    "club_name": "Deportivo Nopal",
                    "club_short_name": "Nopal",
                    "status": "human",
                    "manager_session_id": "s-other",
                    "claimed_at": "2026-12-10T00:00:00Z",
                    "version": 2,
                },
            ]
        },
        "leases": {},
        "players": {pid: dict(row) for pid, row in BASE_PLAYERS.items()},
        "budgets": {cid: dict(row) for cid, row in BASE_BUDGETS.items()},
        "transfers": [
            {
                "id": "t0",
                "world_id": "w1",
                "season_id": "s1",
                "player_id": "p4",
                "player_name": "Diego Cruz",
                "from_club_id": None,
                "from_club_name": None,
                "to_club_id": "c1",
                "to_club_name": "Atlético Cañón",
                "fee_cents": 0,
                "wage_cents": 800000,
                "created_at": "2026-12-01T00:00:00Z",
            }
        ],
        "next": 1,
    }


MEMORY_STATE = default_state()


def load_state():
    if not STATE_PATH:
        return MEMORY_STATE
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        return state if isinstance(state, dict) else default_state()
    except (OSError, ValueError):
        return default_state()


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temp, STATE_PATH)


def ok(result):
    return {"ok": True, "result": result}


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def session_for(state, token):
    return state["sessions"].get(token)


def squad_rows(state, club_id):
    return [
        player
        for player in state["players"].values()
        if player["club_id"] == club_id
    ]


def wire_player(player):
    return {
        "id": player["id"],
        "name": player["name"],
        "position": player["position"],
        "age": player["age"],
        "ability": player["ability"],
        "potential": player["potential"],
        "wage_cents": player["wage_cents"],
        "years_remaining": player["years_remaining"],
    }


def sign(state, args):
    if MODE == "database":
        return error("database_unavailable", "database unavailable")

    session = session_for(state, args.get("token"))
    if session is None:
        return error("unauthorized", "invalid session token")

    world_id = args.get("world_id")
    player_id = args.get("player_id")
    to_club_id = args.get("to_club_id")
    from_club_id = args.get("from_club_id")
    fee_cents = int(args.get("fee_cents") or 0)
    wage_cents = int(args.get("wage_cents") or 0)
    years = int(args.get("years") or 0)

    if fee_cents < 0:
        return error("invalid_args", "`fee_cents` must be >= 0")
    if wage_cents <= 0:
        return error("invalid_args", "`wage_cents` must be > 0")
    if not 1 <= years <= 5:
        return error("invalid_args", "`years` must be between 1 and 5")

    if MODE == "budget":
        return error("budget_exceeded", "fee exceeds the transfer budget")
    if MODE == "squad_limit":
        return error("squad_limit", "squad would exceed 26 players")
    if MODE == "lease":
        return error("lease_required", "claim a seat or acquire the host lease")
    if MODE == "not_your_club":
        return error("not_your_club", "another session controls the buying club")

    player = state["players"].get(player_id)
    if player is None:
        return error("not_found", "player not found: " + str(player_id))

    if from_club_id == to_club_id:
        return error("same_club", "the selling club and buying club are the same")
    if from_club_id:
        if player["club_id"] != from_club_id:
            return error(
                "free_agent_mismatch",
                "player is not under contract at the selling club",
            )
    elif player["club_id"] is not None:
        return error(
            "free_agent_mismatch",
            "player is under contract at " + str(player["club_id"]),
        )

    seats = state["seats"].get(world_id, [])
    seat = next((s for s in seats if s["club_id"] == to_club_id), None)
    lease = state["leases"].get(world_id)
    owns_seat = bool(
        seat
        and seat["status"] == "human"
        and seat["manager_session_id"] == session["session_id"]
    )
    owns_lease = bool(
        lease and lease["owner_session_id"] == session["session_id"]
    )
    if not owns_seat and not owns_lease:
        held_elsewhere = bool(
            seat
            and seat["status"] == "human"
            and seat["manager_session_id"] != session["session_id"]
        ) or bool(
            lease and lease["owner_session_id"] != session["session_id"]
        )
        if held_elsewhere:
            return error(
                "not_your_club",
                "another session controls the buying club",
            )
        return error(
            "lease_required",
            "claim a seat or acquire the host lease",
        )

    buyer = state["budgets"].get(to_club_id)
    seller = state["budgets"].get(from_club_id) if from_club_id else None
    if buyer is None:
        return error("not_found", "club not found: " + str(to_club_id))

    if fee_cents > buyer["budget_cents"]:
        return error("budget_exceeded", "fee exceeds the transfer budget")
    active_wages = sum(
        player_row["wage_cents"]
        for player_row in state["players"].values()
        if player_row["club_id"] == to_club_id
    )
    if active_wages + wage_cents > buyer["wage_budget_cents"]:
        return error("budget_exceeded", "wage exceeds the payroll budget")
    if len(squad_rows(state, to_club_id)) + 1 > 26:
        return error("squad_limit", "squad would exceed 26 players")

    if seller is not None:
        seller["budget_cents"] += fee_cents
    buyer["budget_cents"] -= fee_cents

    player["club_id"] = to_club_id
    player["wage_cents"] = wage_cents
    player["years_remaining"] = years

    transfer_id = "t" + str(state["next"])
    state["next"] += 1
    transfer = {
        "id": transfer_id,
        "world_id": world_id,
        "season_id": "s1",
        "player_id": player_id,
        "player_name": player["name"],
        "from_club_id": from_club_id,
        "from_club_name": CLUBS.get(from_club_id) if from_club_id else None,
        "to_club_id": to_club_id,
        "to_club_name": CLUBS.get(to_club_id, ""),
        "fee_cents": fee_cents,
        "wage_cents": wage_cents,
        "created_at": "2026-12-10T12:00:00Z",
    }
    state["transfers"].insert(0, transfer)
    contract = {
        "id": "k" + transfer_id,
        "world_id": world_id,
        "player_id": player_id,
        "club_id": to_club_id,
        "wage_cents": wage_cents,
        "years_remaining": years,
        "signed_on": "2026-12-10",
        "expires_on": "2029-12-10",
        "active": True,
    }
    return ok(
        {
            "transfer": transfer,
            "buyer": buyer,
            "seller": seller,
            "contract": contract,
        }
    )


def owns_club(state, session, world_id, club_id):
    seats = state["seats"].get(world_id, [])
    seat = next((s for s in seats if s["club_id"] == club_id), None)
    lease = state["leases"].get(world_id)
    owns_seat = bool(
        seat
        and seat["status"] == "human"
        and seat["manager_session_id"] == session["session_id"]
    )
    owns_lease = bool(
        lease and lease["owner_session_id"] == session["session_id"]
    )
    return owns_seat or owns_lease


def authorize(state, args, mode_code):
    session = session_for(state, args.get("token"))
    if session is None:
        return None, error("unauthorized", "invalid session token")
    if MODE == "database":
        return None, error("database_unavailable", "database unavailable")
    if MODE in ("budget", "squad_limit", "not_your_club", "lease"):
        codes = {
            "budget": ("budget_exceeded", "wage exceeds the payroll budget"),
            "squad_limit": (
                "squad_limit",
                "squad would drop below 14 players",
            ),
            "not_your_club": (
                "not_your_club",
                "another session controls the club",
            ),
            "lease": (
                "lease_required",
                "claim a seat or acquire the host lease",
            ),
        }
        code, message = codes[MODE]
        return None, error(code, message)

    world_id = args.get("world_id")
    club_id = args.get("club_id")
    if not owns_club(state, session, world_id, club_id):
        seats = state["seats"].get(world_id, [])
        seat = next((s for s in seats if s["club_id"] == club_id), None)
        lease = state["leases"].get(world_id)
        held_elsewhere = bool(
            seat
            and seat["status"] == "human"
            and seat["manager_session_id"] != session["session_id"]
        ) or bool(
            lease and lease["owner_session_id"] != session["session_id"]
        )
        if held_elsewhere:
            return None, error(
                "not_your_club", "another session controls the club"
            )
        return None, error(
            "lease_required", "claim a seat or acquire the host lease"
        )
    return session, None


def renew_contract(state, args):
    session, failure = authorize(state, args, "budget")
    if failure is not None:
        return failure

    world_id = args.get("world_id")
    club_id = args.get("club_id")
    player_id = args.get("player_id")
    wage_cents = int(args.get("wage_cents") or 0)
    years = int(args.get("years") or 0)
    if wage_cents <= 0:
        return error("invalid_args", "`wage_cents` must be > 0")
    if not 1 <= years <= 5:
        return error("invalid_args", "`years` must be between 1 and 5")

    player = state["players"].get(player_id)
    if player is None or player["club_id"] != club_id:
        return error("not_found", "player not found at that club")

    budget = state["budgets"].get(club_id)
    if budget is None:
        return error("not_found", "club not found: " + str(club_id))
    active_wages = sum(
        row["wage_cents"]
        for row in state["players"].values()
        if row["club_id"] == club_id and row["id"] != player_id
    )
    if active_wages + wage_cents > budget["wage_budget_cents"]:
        return error("budget_exceeded", "wage exceeds the payroll budget")

    player["wage_cents"] = wage_cents
    player["years_remaining"] = years
    contract = {
        "id": "k-" + player_id,
        "world_id": world_id,
        "player_id": player_id,
        "club_id": club_id,
        "wage_cents": wage_cents,
        "years_remaining": years,
        "signed_on": "2026-12-11",
        "expires_on": "2029-06-30",
        "active": True,
    }
    return ok(
        {
            "world_id": world_id,
            "club_id": club_id,
            "player_id": player_id,
            "contract": contract,
            "club": budget,
        }
    )


def release_contract(state, args):
    session, failure = authorize(state, args, "squad_limit")
    if failure is not None:
        return failure

    world_id = args.get("world_id")
    club_id = args.get("club_id")
    player_id = args.get("player_id")
    player = state["players"].get(player_id)
    if player is None or player["club_id"] != club_id:
        return error("not_found", "player not found at that club")

    player["club_id"] = None
    player["wage_cents"] = 0
    player["years_remaining"] = 0
    squad_size = len(squad_rows(state, club_id))
    return ok(
        {
            "released": True,
            "player_id": player_id,
            "club_id": club_id,
            "squad_size": squad_size,
        }
    )


def respond(name, args):
    state = load_state()

    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok(
            {
                "worlds": [
                    {
                        "id": "w1",
                        "name": "Live World",
                        "status": "lobby",
                        "created_at": "2026-12-10T00:00:00Z",
                    }
                ]
            }
        )
    if name == "season.list":
        return ok(
            {
                "seasons": [
                    {
                        "id": "s1",
                        "world_id": "w1",
                        "competition_id": "c1",
                        "edition_id": "e1",
                        "name": "2026-27",
                        "status": "running",
                        "seed": 7,
                        "starts_on": "2026-08-01",
                        "ends_on": "2027-05-01",
                    }
                ]
            }
        )
    if name == "league.table":
        return ok({"world_id": "w1", "season_id": "s1", "rows": TABLE})
    if name == "season.summary":
        return ok(
            {
                "season": {"id": "s1", "name": "2026-27"},
                "champion": TABLE[0],
                "matches_played": 17,
                "total_goals": 42,
                "counts": {"clubs": 3, "players": 4},
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": CLUBS.get(club_id, "Unknown"),
                    "stadium": "Estadio Signing",
                },
                "players": [
                    wire_player(player)
                    for player in squad_rows(state, club_id)
                ],
            }
        )
    if name == "clubs.finances":
        club_id = args.get("club_id", "c1")
        budget = state["budgets"].get(club_id)
        if budget is None:
            return error("not_found", "club not found: " + str(club_id))
        annual = sum(
            player["wage_cents"]
            for player in state["players"].values()
            if player["club_id"] == club_id
        )
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "club_id": club_id,
                "season_id": args.get("season_id") or "s1",
                "budget_cents": budget["budget_cents"],
                "wage_budget_cents": budget["wage_budget_cents"],
                "annual_wage_cents": annual,
                "entries": [],
                "totals": {
                    "matchday": 0,
                    "wages": -annual,
                    "transfer": 0,
                    "prize": 0,
                    "other": 0,
                    "net": -annual,
                },
            }
        )
    if name == "transfers.list":
        return ok({"transfers": state["transfers"]})
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": "w1",
                "season_id": "s1",
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        session_id = "s-" + display.lower().replace(" ", "-")
        token = "tok-" + session_id
        state["sessions"][token] = {
            "session_id": session_id,
            "display_name": display,
        }
        save_state(state)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": {"id": "a-" + session_id, "display_name": display},
            }
        )
    if name == "session.resume":
        session = session_for(state, args.get("token"))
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
        if token not in state["sessions"]:
            return error("unauthorized", "invalid session token")
        state["sessions"].pop(token)
        save_state(state)
        return ok({"revoked": True})
    if name == "world.seats":
        world_id = args.get("world_id")
        return ok(
            {
                "world_id": world_id,
                "seats": state["seats"].get(world_id, []),
            }
        )
    if name == "clubs.claim":
        session = session_for(state, args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        club_id = args.get("club_id")
        seats = state["seats"].get(world_id)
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
        save_state(state)
        return ok({"world_id": world_id, "seat": seat})
    if name in ("host.acquire", "host.renew", "host.release"):
        session = session_for(state, args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = state["leases"].get(world_id)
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
            state["leases"][world_id] = {
                "world_id": world_id,
                "owner_session_id": session["session_id"],
                "epoch": epoch,
                "expires_at": "2026-12-10T00:00:30Z",
            }
            save_state(state)
            return ok(state["leases"][world_id])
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
            save_state(state)
            return ok(lease)
        state["leases"].pop(world_id)
        save_state(state)
        return ok({"released": True})
    if name == "transfers.sign":
        result = sign(state, args)
        if result.get("ok") is True:
            save_state(state)
        return result
    if name == "contracts.renew":
        result = renew_contract(state, args)
        if result.get("ok") is True:
            save_state(state)
        return result
    if name == "contracts.release":
        result = release_contract(state, args)
        if result.get("ok") is True:
            save_state(state)
        return result
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0S1",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""


FAKE_AI_MARKET_SERVER = """
import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

CLUBS = {"c1": "Atlético Cañón", "c2": "Deportivo Nopal", "c9": "Real Volcán"}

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


def default_state():
    return {
        "sessions": {},
        "seats": {
            "w1": [
                {
                    "world_id": "w1",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "club_short_name": "Cañón",
                    "status": "open",
                    "manager_session_id": None,
                    "claimed_at": None,
                    "version": 1,
                },
                {
                    "world_id": "w1",
                    "club_id": "c2",
                    "club_name": "Deportivo Nopal",
                    "club_short_name": "Nopal",
                    "status": "human",
                    "manager_session_id": "s-other",
                    "claimed_at": "2026-12-10T00:00:00Z",
                    "version": 2,
                },
            ]
        },
        "leases": {},
        "players": {
            "p1": {
                "id": "p1",
                "name": "Juan Pérez",
                "position": "GK",
                "age": 30,
                "ability": 80,
                "potential": 85,
                "wage_cents": 1200000,
                "years_remaining": 2,
                "club_id": "c1",
            },
            "p5": {
                "id": "p5",
                "name": "Ana Keeper",
                "position": "GK",
                "age": 22,
                "ability": 75,
                "potential": 84,
                "wage_cents": 0,
                "years_remaining": 0,
                "club_id": None,
            },
        },
        "transfers": [
            {
                "id": "t0",
                "world_id": "w1",
                "season_id": "s1",
                "player_id": "p4",
                "player_name": "Diego Cruz",
                "from_club_id": None,
                "from_club_name": None,
                "to_club_id": "c1",
                "to_club_name": "Atlético Cañón",
                "fee_cents": 0,
                "wage_cents": 800000,
                "created_at": "2026-12-01T00:00:00Z",
            }
        ],
        "next": 1,
        "ai_done": False,
    }


MEMORY_STATE = default_state()


def load_state():
    if not STATE_PATH:
        return MEMORY_STATE
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        return state if isinstance(state, dict) else default_state()
    except (OSError, ValueError):
        return default_state()


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temp, STATE_PATH)


def ok(result):
    return {"ok": True, "result": result}


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def session_for(state, token):
    return state["sessions"].get(token)


def wire_player(player):
    return {
        "id": player["id"],
        "name": player["name"],
        "position": player["position"],
        "age": player["age"],
        "ability": player["ability"],
        "potential": player["potential"],
        "wage_cents": player["wage_cents"],
        "years_remaining": player["years_remaining"],
    }


def squad_rows(state, club_id):
    return [
        player
        for player in state["players"].values()
        if player["club_id"] == club_id
    ]


def ai_market(state, args):
    session = session_for(state, args.get("token"))
    if session is None:
        return error("unauthorized", "invalid session token")

    if MODE == "lease_held":
        return error(
            "lease_held",
            "world lease is held by another session",
            {
                "world_id": args.get("world_id"),
                "owner_session_id": "s-other",
                "epoch": 3,
                "expires_at": "2026-12-10T00:00:30Z",
            },
        )
    if MODE == "unauthorized":
        return error("unauthorized", "host lease required")
    if MODE == "invalid_args":
        return error("invalid_args", "`max_moves` must be between 1 and 50")

    max_moves = int(args.get("max_moves") or 3)
    if not 1 <= max_moves <= 50:
        return error("invalid_args", "`max_moves` must be between 1 and 50")

    world_id = args.get("world_id")
    lease = state["leases"].get(world_id)
    if lease is None or lease["owner_session_id"] != session["session_id"]:
        return error("unauthorized", "host lease required")

    if MODE == "empty" or state["ai_done"]:
        return ok({"moves": [], "clubs_changed": 0})

    player = state["players"]["p5"]
    player["club_id"] = "c1"
    player["wage_cents"] = 900000
    player["years_remaining"] = 2
    transfer = {
        "id": "t" + str(state["next"]),
        "world_id": world_id,
        "season_id": "s1",
        "player_id": "p5",
        "player_name": player["name"],
        "from_club_id": None,
        "from_club_name": None,
        "to_club_id": "c1",
        "to_club_name": CLUBS["c1"],
        "fee_cents": 0,
        "wage_cents": 900000,
        "created_at": "2026-12-10T12:00:00Z",
    }
    state["next"] += 1
    state["transfers"].insert(0, transfer)
    state["ai_done"] = True
    save_state(state)
    return ok(
        {
            "moves": [
                {
                    "club_id": "c1",
                    "club_name": CLUBS["c1"],
                    "player_id": "p5",
                    "player_name": player["name"],
                    "from_club_id": None,
                    "fee_cents": 0,
                    "reason": "goalkeeper shortage",
                }
            ],
            "clubs_changed": 1,
        }
    )


def respond(name, args):
    state = load_state()

    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok(
            {
                "worlds": [
                    {
                        "id": "w1",
                        "name": "Live World",
                        "status": "lobby",
                        "created_at": "2026-12-10T00:00:00Z",
                    }
                ]
            }
        )
    if name == "season.list":
        return ok(
            {
                "seasons": [
                    {
                        "id": "s1",
                        "world_id": "w1",
                        "competition_id": "c1",
                        "edition_id": "e1",
                        "name": "2026-27",
                        "status": "running",
                        "seed": 7,
                        "starts_on": "2026-08-01",
                        "ends_on": "2027-05-01",
                    }
                ]
            }
        )
    if name == "league.table":
        return ok({"world_id": "w1", "season_id": "s1", "rows": TABLE})
    if name == "season.summary":
        return ok(
            {
                "season": {"id": "s1", "name": "2026-27"},
                "champion": TABLE[0],
                "matches_played": 17,
                "total_goals": 42,
                "counts": {"clubs": 3, "players": len(state["players"])},
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": CLUBS.get(club_id, "Unknown"),
                    "stadium": "Estadio AI Market",
                },
                "players": [
                    wire_player(player)
                    for player in squad_rows(state, club_id)
                ],
            }
        )
    if name == "transfers.list":
        return ok({"transfers": state["transfers"]})
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": "w1",
                "season_id": "s1",
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        session_id = "s-" + display.lower().replace(" ", "-")
        token = "tok-" + session_id
        state["sessions"][token] = {
            "session_id": session_id,
            "display_name": display,
        }
        save_state(state)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": {"id": "a-" + session_id, "display_name": display},
            }
        )
    if name == "session.resume":
        session = session_for(state, args.get("token"))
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
        if token not in state["sessions"]:
            return error("unauthorized", "invalid session token")
        state["sessions"].pop(token)
        save_state(state)
        return ok({"revoked": True})
    if name == "world.seats":
        world_id = args.get("world_id")
        return ok(
            {
                "world_id": world_id,
                "seats": state["seats"].get(world_id, []),
            }
        )
    if name == "clubs.claim":
        session = session_for(state, args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        club_id = args.get("club_id")
        seats = state["seats"].get(world_id)
        if seats is None:
            return error("not_found", "world not found")
        seat = next((s for s in seats if s["club_id"] == club_id), None)
        if seat is None:
            return error("not_found", "seat not found")
        if seat["status"] == "human" or args.get("expected_version") != seat["version"]:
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
        save_state(state)
        return ok({"world_id": world_id, "seat": seat})
    if name in ("host.acquire", "host.renew", "host.release"):
        session = session_for(state, args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = state["leases"].get(world_id)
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
            state["leases"][world_id] = {
                "world_id": world_id,
                "owner_session_id": session["session_id"],
                "epoch": epoch,
                "expires_at": "2026-12-10T00:00:30Z",
            }
            save_state(state)
            return ok(state["leases"][world_id])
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
            save_state(state)
            return ok(lease)
        state["leases"].pop(world_id)
        save_state(state)
        return ok({"released": True})
    if name == "world.ai_market":
        return ai_market(state, args)
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AM",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""


FAKE_OFFSEASON_SERVER = """
import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

CLUBS = {
    "c1": "Atlético Cañón",
    "c2": "Deportivo Nopal",
    "c9": "Real Volcán",
}

SEASON_ONE = {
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

SEASON_TWO = {
    "id": "s2",
    "world_id": "w1",
    "competition_id": "c1",
    "edition_id": "e2",
    "name": "2027-28",
    "status": "scheduled",
    "seed": 11,
    "starts_on": "2027-08-01",
    "ends_on": "2028-05-01",
}

TABLE_ONE = [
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

TABLE_TWO = [
    {
        "position": 1,
        "club_id": "c1",
        "club_name": "Atlético Cañón",
        "played": 0,
        "won": 0,
        "drawn": 0,
        "lost": 0,
        "goals_for": 0,
        "goals_against": 0,
        "points": 0,
    },
    {
        "position": 2,
        "club_id": "c9",
        "club_name": "Real Volcán",
        "played": 0,
        "won": 0,
        "drawn": 0,
        "lost": 0,
        "goals_for": 0,
        "goals_against": 0,
        "points": 0,
    },
]

PLAYERS = [
    {
        "id": "p1",
        "name": "Juan Pérez",
        "position": "GK",
        "age": 30,
        "ability": 80,
        "potential": 85,
        "wage_cents": 1200000,
        "years_remaining": 2,
    },
    {
        "id": "p2",
        "name": "Luis Ramírez",
        "position": "FW",
        "age": 27,
        "ability": 88,
        "potential": 90,
        "wage_cents": 3400000,
        "years_remaining": 3,
    },
]

DEFAULT_STATE = {"offseason": False}
MEMORY_STATE = {"offseason": False}


def ok(result):
    return {"ok": True, "result": result}


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def load_state():
    if not STATE_PATH:
        return MEMORY_STATE
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else dict(DEFAULT_STATE)
    except (OSError, ValueError):
        return dict(DEFAULT_STATE)


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temp, STATE_PATH)


def season_one_summary():
    return {
        "season": SEASON_ONE,
        "champion": TABLE_ONE[0],
        "matches_played": 17,
        "total_goals": 42,
        "counts": {"clubs": 3, "players": len(PLAYERS)},
    }


def season_two_summary():
    return {
        "season": SEASON_TWO,
        "champion": None,
        "matches_played": 0,
        "total_goals": 0,
        "counts": {"clubs": 3, "players": len(PLAYERS)},
    }


def offseason_result():
    return {
        "world_id": "w1",
        "season_id": "s1",
        "finished": True,
        "champion": TABLE_ONE[0],
        "standings": TABLE_ONE,
        "contracts": {
            "expired": [
                {
                    "contract_id": "k1",
                    "player_id": "p2",
                    "player_name": "Luis Ramírez",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "wage_cents": 3400000,
                }
            ],
            "renewed": [
                {
                    "contract_id": "k2",
                    "player_id": "p1",
                    "player_name": "Juan Pérez",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "years": 2,
                }
            ],
        },
        "youth": [
            {
                "player_id": "y1",
                "name": "Canterano Uno",
                "club_id": "c1",
                "club_name": "Atlético Cañón",
                "age": 17,
                "position": "MF",
                "ability": 40,
                "potential": 80,
            }
        ],
        "development": {
            "best_improver": {
                "player_id": "p1",
                "player_name": "Juan Pérez",
                "club_id": "c1",
                "from": 80,
                "to": 83,
                "delta": 3,
            },
            "changes": [],
        },
        "finances": [
            {
                "club_id": "c9",
                "club_name": "Real Volcán",
                "position": 1,
                "prize_cents": 2000000,
                "budget_cents": 7000000,
                "wage_budget_cents": 20000000,
            }
        ],
        "next_season": {
            "id": "s2",
            "name": "2027-28",
            "status": "scheduled",
            "seed": 11,
            "starts_on": "2027-08-01",
            "ends_on": "2028-05-01",
            "fixtures": 28,
        },
        "fixtures_created": 28,
        "digest": "0f3c1a9b7e3d5068",
    }


def run_offseason(state, args):
    session = state.get("sessions", {}).get(args.get("token"))
    if session is None:
        return error("unauthorized", "invalid session token")

    if MODE == "season_not_finished":
        return error(
            "season_not_finished",
            "season still has unplayed fixtures",
        )
    if MODE == "lease_held":
        return error(
            "lease_held",
            "world lease is held by another session",
            {
                "world_id": args.get("world_id"),
                "owner_session_id": "s-other",
                "epoch": 3,
                "expires_at": "2026-12-10T00:00:30Z",
            },
        )
    if MODE == "unauthorized":
        return error("unauthorized", "host lease required")
    if MODE == "not_found":
        return error("not_found", "season not found")

    lease = state.get("leases", {}).get(args.get("world_id"))
    if lease is None or lease["owner_session_id"] != session["session_id"]:
        return error("unauthorized", "host lease required")

    if state.get("offseason"):
        return error("invalid_args", "season is already finished")

    state["offseason"] = True
    save_state(state)
    return ok(offseason_result())


def respond(name, args):
    state = load_state()

    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok(
            {
                "worlds": [
                    {
                        "id": "w1",
                        "name": "Liga MX",
                        "status": "running",
                        "created_at": "2026-12-10T00:00:00Z",
                    }
                ]
            }
        )
    if name == "season.list":
        seasons = [SEASON_ONE]
        if state.get("offseason"):
            seasons.append(SEASON_TWO)
        return ok({"seasons": seasons})
    if name == "league.table":
        rows = TABLE_TWO if args.get("season_id") == "s2" else TABLE_ONE
        return ok(
            {
                "world_id": "w1",
                "season_id": args.get("season_id", "s1"),
                "rows": rows,
            }
        )
    if name == "season.summary":
        if args.get("season_id") == "s2":
            return ok(season_two_summary())
        return ok(season_one_summary())
    if name == "clubs.board":
        club_id = args.get("club_id", "c1")
        if args.get("season_id") == "s2":
            objective = {
                "expectation": "title",
                "target_position": 1,
                "confidence": 75,
                "status": "pending",
                "updated_at": "2027-06-01T00:00:00Z",
            }
        else:
            objective = {
                "expectation": "survive",
                "target_position": 8,
                "confidence": 40,
                "status": "pending",
                "updated_at": "2026-08-01T00:00:00Z",
            }
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "club_id": club_id,
                "club_name": CLUBS.get(club_id, "Unknown"),
                "season_id": args.get("season_id") or "s1",
                "objective": objective,
                "history": [],
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": CLUBS.get(club_id, "Unknown"),
                    "stadium": "Estadio Offseason",
                },
                "players": PLAYERS,
                "contracts": [],
            }
        )
    if name == "transfers.list":
        return ok({"transfers": []})
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": "w1",
                "season_id": args.get("season_id", "s1"),
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        session_id = "s-" + display.lower().replace(" ", "-")
        token = "tok-" + session_id
        state.setdefault("sessions", {})[token] = {
            "session_id": session_id,
            "display_name": display,
        }
        save_state(state)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": {"id": "a-" + session_id, "display_name": display},
            }
        )
    if name == "session.resume":
        session = state.get("sessions", {}).get(args.get("token"))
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
    if name == "world.seats":
        return ok(
            {
                "world_id": args.get("world_id"),
                "seats": [
                    {
                        "world_id": "w1",
                        "club_id": "c1",
                        "club_name": "Atlético Cañón",
                        "club_short_name": "Cañón",
                        "status": "open",
                        "manager_session_id": None,
                        "claimed_at": None,
                        "version": 1,
                    }
                ],
            }
        )
    if name in ("host.acquire", "host.renew", "host.release"):
        session = state.get("sessions", {}).get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        leases = state.setdefault("leases", {})
        lease = leases.get(world_id)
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
            leases[world_id] = {
                "world_id": world_id,
                "owner_session_id": session["session_id"],
                "epoch": epoch,
                "expires_at": "2026-12-10T00:00:30Z",
            }
            save_state(state)
            return ok(leases[world_id])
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
            save_state(state)
            return ok(lease)
        leases.pop(world_id)
        save_state(state)
        return ok({"released": True})
    if name == "world.offseason":
        return run_offseason(state, args)
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0OF",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""


FAKE_CREATE_SERVER = """
import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

ACCOUNTS = {}
SESSIONS = {}
SESSION_COUNTS = {}


def slug(display):
    return display.lower().replace(" ", "-")


def account_value(account):
    return {"id": account["id"], "display_name": account["display_name"]}


def new_session(account):
    count = int(SESSION_COUNTS.get(account["id"], 0))
    SESSION_COUNTS[account["id"]] = count + 1
    base = "s-" + slug(account["display_name"])
    session_id = base if count == 0 else base + "-" + str(count + 1)
    token = "tok-" + session_id
    SESSIONS[token] = {
        "session_id": session_id,
        "display_name": account["display_name"],
        "account_id": account["id"],
    }
    return session_id, token

BASE_WORLD = {
    "id": "w1",
    "name": "Liga MX",
    "status": "active",
    "created_at": "2026-12-10T00:00:00Z",
}

JOINED_WORLD = {
    "id": "w2",
    "name": "Copa Invitación",
    "status": "lobby",
    "created_at": "2026-12-11T00:00:00Z",
}

BASE_SEASON = {
    "id": "s1",
    "world_id": "w1",
    "competition_id": "c1",
    "edition_id": "e1",
    "name": "2026-27",
    "status": "running",
    "seed": 7,
    "starts_on": "2026-08-01",
    "ends_on": "2027-05-01",
}

NEW_SEASON = {
    "id": "s2",
    "world_id": "w2",
    "competition_id": "c1",
    "edition_id": "e2",
    "name": "2026-27",
    "status": "scheduled",
    "seed": 99,
    "starts_on": "2026-08-01",
    "ends_on": "2027-05-01",
}

BASE_TABLE = [
    {
        "position": 1,
        "club_id": "c9",
        "club_name": "Real Volcán",
        "played": 1,
        "won": 1,
        "drawn": 0,
        "lost": 0,
        "goals_for": 2,
        "goals_against": 0,
        "points": 3,
    },
    {
        "position": 2,
        "club_id": "c1",
        "club_name": "Atlético Cañón",
        "played": 1,
        "won": 0,
        "drawn": 0,
        "lost": 1,
        "goals_for": 0,
        "goals_against": 2,
        "points": 0,
    },
]

NEW_TABLE = [
    {
        "position": 1,
        "club_id": "c1",
        "club_name": "Atlético Cañón",
        "played": 0,
        "won": 0,
        "drawn": 0,
        "lost": 0,
        "goals_for": 0,
        "goals_against": 0,
        "points": 0,
    },
    {
        "position": 2,
        "club_id": "c2",
        "club_name": "Deportivo Nopal",
        "played": 0,
        "won": 0,
        "drawn": 0,
        "lost": 0,
        "goals_for": 0,
        "goals_against": 0,
        "points": 0,
    },
]

BASE_SEATS = [
    {
        "world_id": "w1",
        "club_id": "c1",
        "club_name": "Atlético Cañón",
        "club_short_name": "Cañón",
        "status": "open",
        "manager_session_id": None,
        "manager_account_id": None,
        "claimed_at": None,
        "version": 1,
    }
]

NEW_SEATS = [
    {
        "world_id": "w2",
        "club_id": "c1",
        "club_name": "Atlético Cañón",
        "club_short_name": "Cañón",
        "status": "open",
        "manager_session_id": None,
        "manager_account_id": None,
        "claimed_at": None,
        "version": 1,
    },
    {
        "world_id": "w2",
        "club_id": "c2",
        "club_name": "Deportivo Nopal",
        "club_short_name": "Nopal",
        "status": "open",
        "manager_session_id": None,
        "manager_account_id": None,
        "claimed_at": None,
        "version": 1,
    },
]


def load_state():
    if not STATE_PATH:
        return {"created": False}
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {"created": False}
    except (OSError, ValueError):
        return {"created": False}


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temp, STATE_PATH)


def ok(result):
    return {"ok": True, "result": result}


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def created_world(state):
    return {
        "id": "w2",
        "name": state.get("name") or "Nueva Liga",
        "status": "scheduled",
        "created_at": "2026-12-11T00:00:00Z",
    }


def respond(name, args):
    state = load_state()

    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        worlds = [dict(BASE_WORLD)]
        if state.get("joined"):
            worlds.append(dict(JOINED_WORLD))
        if state.get("created"):
            worlds.append(created_world(state))
        for world in worlds:
            world["your_clubs"] = []
        return ok({"worlds": worlds})
    if name == "season.list":
        if args.get("world_id") == "w2":
            return ok({"seasons": [NEW_SEASON]})
        return ok({"seasons": [BASE_SEASON]})
    if name == "league.table":
        rows = NEW_TABLE if args.get("world_id") == "w2" else BASE_TABLE
        return ok(
            {
                "world_id": args.get("world_id"),
                "season_id": args.get("season_id"),
                "rows": rows,
            }
        )
    if name == "season.summary":
        if args.get("world_id") == "w2":
            return ok(
                {
                    "season": NEW_SEASON,
                    "champion": NEW_TABLE[0],
                    "matches_played": 0,
                    "total_goals": 0,
                    "counts": {"clubs": 18, "players": 360},
                }
            )
        return ok(
            {
                "season": BASE_SEASON,
                "champion": BASE_TABLE[0],
                "matches_played": 1,
                "total_goals": 2,
                "counts": {"clubs": 18, "players": 360},
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": "Atlético Cañón",
                    "stadium": "Estadio Nuevo",
                },
                "players": [
                    {
                        "id": "p1",
                        "name": "Juan Pérez",
                        "position": "GK",
                        "age": 30,
                        "ability": 80,
                        "potential": 85,
                        "wage_cents": 1200000,
                        "years_remaining": 2,
                    }
                ],
            }
        )
    if name == "transfers.list":
        return ok({"transfers": []})
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": args.get("world_id"),
                "season_id": args.get("season_id"),
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "world.seats":
        world_id = args.get("world_id")
        seats = NEW_SEATS if world_id == "w2" else BASE_SEATS
        return ok({"world_id": world_id, "seats": seats})
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        if display in ACCOUNTS:
            return error("conflict", "display name is already in use")
        account = {
            "id": "a-" + slug(display),
            "display_name": display,
            "password": password,
        }
        ACCOUNTS[display] = account
        session_id, token = new_session(account)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
            }
        )
    if name == "session.login":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        account = ACCOUNTS.get(display)
        if account is None:
            return error("not_found", "no account with that display name")
        if account["password"] != password:
            return error("unauthorized", "wrong password")
        session_id, token = new_session(account)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
            }
        )
    if name == "session.resume":
        session = SESSIONS.get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        account = next(
            (
                row
                for row in ACCOUNTS.values()
                if row["id"] == session.get("account_id")
            ),
            {
                "id": session.get("account_id") or "a-" + session["session_id"],
                "display_name": session["display_name"],
            },
        )
        return ok(
            {
                "session_id": session["session_id"],
                "created_at": "2026-12-10T00:00:00Z",
                "expires_at": "2026-12-11T00:00:00Z",
                "account": account_value(account),
            }
        )
    if name == "session.revoke":
        token = args.get("token")
        if token not in SESSIONS:
            return error("unauthorized", "invalid session token")
        SESSIONS.pop(token)
        return ok({"revoked": True})
    if name == "session.join":
        if MODE == "invite_expired":
            return error("invite_expired", "invite code has expired")
        if MODE == "invite_exhausted":
            return error("invite_exhausted", "invite code has no uses left")
        if MODE == "join_unauthorized":
            return error("unauthorized", "invalid invite code")
        if MODE == "join_conflict":
            return error("conflict", "seat is already claimed")
        if MODE == "join_invalid_args":
            return error("invalid_args", "`invite_code` must be 1-64 characters")
        code = str(args.get("invite_code") or "").strip()
        if not code or len(code) > 64:
            return error("invalid_args", "`invite_code` must be 1-64 characters")
        token = args.get("token")
        session = SESSIONS.get(token) if token else None
        issued = None
        if session is None:
            display = str(args.get("display_name") or "").strip()
            password = str(args.get("password") or "")
            if not display or len(display) > 64:
                return error(
                    "invalid_args", "`display_name` must be 1-64 characters"
                )
            if len(password) < 8:
                return error(
                    "invalid_args", "`password` must be at least 8 characters"
                )
            account = ACCOUNTS.get(display)
            if account is None:
                account = {
                    "id": "a-" + slug(display),
                    "display_name": display,
                    "password": password,
                }
                ACCOUNTS[display] = account
            elif account["password"] != password:
                return error("unauthorized", "wrong password")
            session_id, issued = new_session(account)
            session = SESSIONS[issued]
        state = load_state()
        state["joined"] = True
        save_state(state)
        account = next(
            (
                row
                for row in ACCOUNTS.values()
                if row["id"] == session.get("account_id")
            ),
            {
                "id": session.get("account_id") or "a-" + session["session_id"],
                "display_name": session["display_name"],
            },
        )
        result = {
            "session_id": session["session_id"],
            "expires_at": "2026-12-11T00:00:00Z",
            "account": account_value(account),
            "world": JOINED_WORLD,
            "role": "manager",
            "invite": {
                "id": "i1",
                "code": code,
                "world_id": JOINED_WORLD["id"],
                "role": "manager",
            },
        }
        if issued is not None:
            result["token"] = issued
        return ok(result)
    if name == "world.create":
        session = SESSIONS.get(args.get("token"))
        if MODE == "unauthorized" or session is None:
            return error("unauthorized", "session token is not valid")
        if MODE == "invalid_args":
            return error("invalid_args", "`name` must be 1-64 characters")
        if MODE == "catalog_missing":
            return error("catalog_missing", "catalog seed is not available")
        if MODE == "catalog_invalid":
            return error("catalog_invalid", "catalog seed failed validation")
        if MODE == "database":
            return error("database_unavailable", "database unavailable")

        name = str(args.get("name") or "").strip()
        if not name or len(name) > 64:
            return error("invalid_args", "`name` must be 1-64 characters")
        seed = args.get("seed")
        state = {"created": True, "name": name, "seed": seed}
        save_state(state)
        return ok(
            {
                "world_id": "w2",
                "season_id": "s2",
                "name": name,
                "clubs": 18,
                "players": 360,
                "fixtures": 306,
                "seats": 18,
                "free_agents": 24,
                "host_epoch": 1,
            }
        )
    if name in ("host.acquire", "host.renew", "host.release"):
        session = SESSIONS.get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        if name == "host.release":
            return ok({"released": True})
        return ok(
            {
                "world_id": args.get("world_id"),
                "owner_session_id": session["session_id"],
                "epoch": 1,
                "expires_at": "2026-12-11T00:01:00Z",
            }
        )
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AC",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""


FAKE_TACTICS_SERVER = """
import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

WORLDS = [
    {
        "id": "w1",
        "name": "Liga Táctica",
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
        "status": "running",
        "seed": 7,
        "starts_on": "2026-08-01",
        "ends_on": "2027-05-01",
    }
]

TABLE = [
    {
        "position": 1,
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
    {
        "position": 2,
        "club_id": "c9",
        "club_name": "Real Volcán",
        "played": 17,
        "won": 11,
        "drawn": 3,
        "lost": 3,
        "goals_for": 33,
        "goals_against": 20,
        "points": 36,
    },
]

PLAYERS = [
    {"id": "t01", "name": "Ana Keeper", "position": "GK", "age": 31,
     "ability": 86, "potential": 88, "wage_cents": 1000000,
     "years_remaining": 2, "club_id": "c1"},
    {"id": "t02", "name": "Beto Suplente", "position": "GK", "age": 24,
     "ability": 70, "potential": 78, "wage_cents": 500000,
     "years_remaining": 3, "club_id": "c1"},
    {"id": "t03", "name": "César Muro", "position": "DF", "age": 28,
     "ability": 82, "potential": 84, "wage_cents": 900000,
     "years_remaining": 2, "club_id": "c1"},
    {"id": "t04", "name": "Diego Línea", "position": "DF", "age": 26,
     "ability": 80, "potential": 85, "wage_cents": 850000,
     "years_remaining": 3, "club_id": "c1"},
    {"id": "t05", "name": "Emiliano Corte", "position": "DF", "age": 30,
     "ability": 78, "potential": 79, "wage_cents": 800000,
     "years_remaining": 1, "club_id": "c1"},
    {"id": "t06", "name": "Fernando Lado", "position": "DF", "age": 23,
     "ability": 76, "potential": 86, "wage_cents": 700000,
     "years_remaining": 4, "club_id": "c1"},
    {"id": "t07", "name": "Gael Cierre", "position": "DF", "age": 25,
     "ability": 74, "potential": 80, "wage_cents": 650000,
     "years_remaining": 2, "club_id": "c1"},
    {"id": "t08", "name": "Hugo Motor", "position": "MF", "age": 27,
     "ability": 85, "potential": 87, "wage_cents": 1100000,
     "years_remaining": 3, "club_id": "c1"},
    {"id": "t09", "name": "Iker Pase", "position": "MF", "age": 29,
     "ability": 83, "potential": 84, "wage_cents": 1000000,
     "years_remaining": 2, "club_id": "c1"},
    {"id": "t10", "name": "Javier Enganche", "position": "MF", "age": 22,
     "ability": 79, "potential": 90, "wage_cents": 800000,
     "years_remaining": 5, "club_id": "c1"},
    {"id": "t11", "name": "Kevin Quite", "position": "MF", "age": 26,
     "ability": 77, "potential": 80, "wage_cents": 750000,
     "years_remaining": 2, "club_id": "c1"},
    {"id": "t12", "name": "Luis Contención", "position": "MF", "age": 31,
     "ability": 75, "potential": 75, "wage_cents": 700000,
     "years_remaining": 1, "club_id": "c1"},
    {"id": "t13", "name": "Mateo Gol", "position": "FW", "age": 25,
     "ability": 90, "potential": 92, "wage_cents": 1500000,
     "years_remaining": 4, "club_id": "c1"},
    {"id": "t14", "name": "Néstor Punta", "position": "FW", "age": 28,
     "ability": 88, "potential": 89, "wage_cents": 1400000,
     "years_remaining": 3, "club_id": "c1"},
    {"id": "t15", "name": "Óscar Área", "position": "FW", "age": 24,
     "ability": 84, "potential": 88, "wage_cents": 1200000,
     "years_remaining": 4, "club_id": "c1"},
    {"id": "t16", "name": "Pablo Recurso", "position": "FW", "age": 21,
     "ability": 80, "potential": 91, "wage_cents": 900000,
     "years_remaining": 5, "club_id": "c1"},
]

PLAYERS_BY_ID = {row["id"]: row for row in PLAYERS}
ALLOWED_FORMATIONS = ["4-4-2", "4-3-3", "3-5-2", "4-2-3-1", "5-3-2"]

SESSIONS = {}
SEATS = {
    "w1": [
        {
            "world_id": "w1",
            "club_id": "c1",
            "club_name": "Atlético Cañón",
            "club_short_name": "Cañón",
            "status": "open",
            "manager_session_id": None,
            "claimed_at": None,
            "version": 1,
        }
    ]
}
LEASES = {}


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def ok(result):
    return {"ok": True, "result": result}


def load_state():
    if not STATE_PATH:
        return {"tactics": {}}
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            data.setdefault("tactics", {})
            return data
    except (OSError, ValueError):
        pass
    return {"tactics": {}}


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temp, STATE_PATH)


def seat_for(world_id, club_id):
    for seat in SEATS.get(world_id, []):
        if seat["club_id"] == club_id:
            return seat
    return None


def owns_club(session, world_id, club_id):
    if not session:
        return False
    if world_id in LEASES:
        lease = LEASES[world_id]
        if lease.get("owner_session_id") == session["session_id"]:
            return True
    seat = seat_for(world_id, club_id)
    return bool(
        seat
        and seat["status"] == "human"
        and seat["manager_session_id"] == session["session_id"]
    )


def team_payload(world_id, club_id):
    key = world_id + ":" + club_id
    stored = load_state()["tactics"].get(key)
    if stored is not None:
        return stored
    return {
        "world_id": world_id,
        "club_id": club_id,
        "formation": "4-4-2",
        "lineup": [],
        "updated_at": None,
    }


def respond(name, args):
    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok({"worlds": WORLDS})
    if name == "season.list":
        return ok({"seasons": SEASONS})
    if name == "league.table":
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "season_id": args.get("season_id", "s1"),
                "rows": TABLE,
            }
        )
    if name == "season.summary":
        return ok(
            {
                "season": SEASONS[0],
                "champion": {"id": "c1", "name": "Atlético Cañón"},
                "matches_played": 17,
                "total_goals": 68,
                "counts": {"clubs": 2, "players": len(PLAYERS)},
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": "Atlético Cañón"
                    if club_id == "c1"
                    else "Club " + str(club_id),
                    "stadium": "Estadio Táctico",
                },
                "players": [
                    dict(row) for row in PLAYERS if row["club_id"] == club_id
                ],
                "contracts": [],
            }
        )
    if name == "transfers.list":
        return ok({"transfers": []})
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "season_id": args.get("season_id", "s1"),
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "tactics.get":
        world_id = args.get("world_id")
        club_id = args.get("club_id")
        if world_id != "w1":
            return error("not_found", "world not found")
        return ok(team_payload(world_id, club_id))
    if name == "tactics.set":
        if MODE == "not_your_club":
            return error(
                "not_your_club",
                "another session controls the club",
            )
        token = args.get("token")
        session = SESSIONS.get(token)
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        club_id = args.get("club_id")
        formation = args.get("formation")
        player_ids = args.get("player_ids")
        if formation not in ALLOWED_FORMATIONS:
            return error("invalid_args", "unsupported formation")
        if not isinstance(player_ids, list) or len(player_ids) != 11:
            return error("invalid_args", "`player_ids` must have exactly 11 ids")
        if len(set(player_ids)) != 11:
            return error("invalid_args", "`player_ids` must be distinct")
        for player_id in player_ids:
            player = PLAYERS_BY_ID.get(player_id)
            if player is None or player["club_id"] != club_id:
                return error(
                    "invalid_args",
                    "player is not active at that club: " + str(player_id),
                )
        if not owns_club(session, world_id, club_id):
            return error(
                "lease_required",
                "claim the club seat or hold the host lease",
            )
        lineup = [
            {
                "player_id": player_id,
                "player_name": PLAYERS_BY_ID[player_id]["name"],
                "position": PLAYERS_BY_ID[player_id]["position"],
            }
            for player_id in player_ids
        ]
        entry = {
            "world_id": world_id,
            "club_id": club_id,
            "formation": formation,
            "lineup": lineup,
            "updated_at": "2026-12-11T00:00:00Z",
        }
        state = load_state()
        state["tactics"][world_id + ":" + club_id] = entry
        save_state(state)
        return ok(entry)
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
                "account": {"id": "a-" + session_id, "display_name": display},
            }
        )
    if name == "session.resume":
        session = SESSIONS.get(args.get("token"))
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
        session = SESSIONS.get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        club_id = args.get("club_id")
        seat = seat_for(world_id, club_id)
        if seat is None:
            return error("not_found", "seat not found")
        expected = args.get("expected_version")
        if seat["status"] == "human" or expected != seat["version"]:
            return error("conflict", "seat is already claimed or changed")
        seat["status"] = "human"
        seat["manager_session_id"] = session["session_id"]
        seat["claimed_at"] = "2026-12-10T00:00:00Z"
        seat["version"] = seat["version"] + 1
        return ok({"world_id": world_id, "seat": seat})
    if name in ("host.acquire", "host.renew", "host.release"):
        session = SESSIONS.get(args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = LEASES.get(world_id)
        if name == "host.acquire":
            if lease is not None and lease["owner_session_id"] != session["session_id"]:
                return error("lease_held", "world lease is held by another session")
            epoch = 1 if lease is None else lease["epoch"] + 1
            LEASES[world_id] = {
                "world_id": world_id,
                "owner_session_id": session["session_id"],
                "epoch": epoch,
                "expires_at": "2026-12-10T00:00:30Z",
            }
            return ok(LEASES[world_id])
        if lease is None or lease["owner_session_id"] != session["session_id"]:
            return error("lease_required", "host lease required")
        if name == "host.renew":
            lease["expires_at"] = "2026-12-10T00:01:00Z"
            return ok(lease)
        LEASES.pop(world_id)
        return ok({"released": True})
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0TX",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""


FAKE_TRAIN_SERVER = """
import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

CLUBS = {"c1": "Atlético Cañón", "c2": "Deportivo Nopal", "c9": "Real Volcán"}

WORLDS = [
    {
        "id": "w1",
        "name": "Live World",
        "status": "running",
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
        "status": "running",
        "seed": 7,
        "starts_on": "2026-08-01",
        "ends_on": "2027-05-01",
    }
]

TABLE = [
    {
        "position": 1,
        "club_id": "c9",
        "club_name": "Real Volcán",
        "played": 3,
        "won": 2,
        "drawn": 1,
        "lost": 0,
        "goals_for": 6,
        "goals_against": 2,
        "points": 7,
    },
    {
        "position": 2,
        "club_id": "c1",
        "club_name": "Atlético Cañón",
        "played": 3,
        "won": 2,
        "drawn": 0,
        "lost": 1,
        "goals_for": 5,
        "goals_against": 3,
        "points": 6,
    },
]

BASE_PLAYERS = [
    {
        "id": "p1",
        "name": "Juan Pérez",
        "position": "GK",
        "age": 24,
        "ability": 80,
        "potential": 85,
        "wage_cents": 1200000,
        "years_remaining": 2,
        "club_id": "c1",
    },
    {
        "id": "p2",
        "name": "Luis Ramírez",
        "position": "FW",
        "age": 27,
        "ability": 88,
        "potential": 90,
        "wage_cents": 3400000,
        "years_remaining": 3,
        "club_id": "c1",
    },
    {
        "id": "p3",
        "name": "Ana Keeper",
        "position": "GK",
        "age": 31,
        "ability": 76,
        "potential": 78,
        "wage_cents": 900000,
        "years_remaining": 2,
        "club_id": "c2",
    },
]

DEFAULT_STATE = {"sessions": {}, "leases": {}, "trained": False, "round": 3}
MEMORY_STATE = {"sessions": {}, "leases": {}, "trained": False, "round": 3}


def ok(result):
    return {"ok": True, "result": result}


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def load_state():
    if not STATE_PATH:
        return MEMORY_STATE
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            return dict(DEFAULT_STATE)
    except (OSError, ValueError):
        return dict(DEFAULT_STATE)
    data.setdefault("sessions", {})
    data.setdefault("leases", {})
    data.setdefault("trained", False)
    data.setdefault("round", 3)
    return data


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temp, STATE_PATH)


def session_for(state, token):
    return state["sessions"].get(token)


def wire_player(state, player):
    ability = player["ability"]
    if player["id"] == "p1" and state.get("trained"):
        ability = 83
    return {
        "id": player["id"],
        "name": player["name"],
        "position": player["position"],
        "age": player["age"],
        "ability": ability,
        "potential": player["potential"],
        "wage_cents": player["wage_cents"],
        "years_remaining": player["years_remaining"],
    }


def squad_rows(state, club_id):
    return [
        wire_player(state, player)
        for player in BASE_PLAYERS
        if player["club_id"] == club_id
    ]


def training(state, args):
    session = session_for(state, args.get("token"))
    if session is None:
        return error("unauthorized", "invalid session token")

    if MODE == "unauthorized":
        return error("unauthorized", "host lease required")
    if MODE == "lease_held":
        return error(
            "lease_held",
            "world lease is held by another session",
            {
                "world_id": args.get("world_id"),
                "owner_session_id": "s-other",
                "epoch": 3,
                "expires_at": "2026-12-10T00:00:30Z",
            },
        )
    if MODE == "no_rounds":
        return error("invalid_args", "no rounds played yet")

    world_id = args.get("world_id")
    lease = state["leases"].get(world_id)
    if lease is None or lease["owner_session_id"] != session["session_id"]:
        return error("unauthorized", "host lease required")

    week = int(state.get("round", 3))
    if MODE == "conflict" or state.get("trained"):
        return error(
            "conflict",
            "training already ran for week " + str(week),
            {"week": week},
        )

    state["trained"] = True
    save_state(state)
    return ok(
        {
            "world_id": world_id,
            "season_id": args.get("season_id"),
            "week": week,
            "players": 2,
            "improved": 1,
            "declined": 0,
            "unchanged": 1,
            "clubs_changed": 1,
            "changes": [
                {
                    "player_id": "p1",
                    "player_name": "Juan Pérez",
                    "club_id": "c1",
                    "old_ability": 80,
                    "new_ability": 83,
                    "old_potential": 85,
                    "new_potential": 85,
                }
            ],
            "top_improvers": [
                {
                    "player_id": "p1",
                    "player_name": "Juan Pérez",
                    "club_id": "c1",
                    "delta": 3,
                    "old_ability": 80,
                    "new_ability": 83,
                    "old_potential": 85,
                    "new_potential": 85,
                }
            ],
            "top_decliners": [],
        }
    )


def respond(name, args):
    state = load_state()

    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok({"worlds": WORLDS})
    if name == "season.list":
        return ok({"seasons": SEASONS})
    if name == "league.table":
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "season_id": args.get("season_id", "s1"),
                "rows": TABLE,
            }
        )
    if name == "season.summary":
        return ok(
            {
                "season": {"id": "s1", "name": "2026-27"},
                "champion": TABLE[0],
                "matches_played": int(state.get("round", 3)),
                "total_goals": 8,
                "counts": {"clubs": 3, "players": len(BASE_PLAYERS)},
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": CLUBS.get(club_id, "Unknown"),
                    "stadium": "Estadio Training",
                },
                "players": squad_rows(state, club_id),
            }
        )
    if name == "transfers.list":
        return ok({"transfers": []})
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": "w1",
                "season_id": "s1",
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "tactics.get":
        return ok(
            {
                "world_id": args.get("world_id", "w1"),
                "club_id": args.get("club_id", "c1"),
                "formation": "4-4-2",
                "lineup": [],
                "updated_at": None,
            }
        )
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        session_id = "s-" + display.lower().replace(" ", "-")
        token = "tok-" + session_id
        state["sessions"][token] = {
            "session_id": session_id,
            "display_name": display,
        }
        save_state(state)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": {"id": "a-" + session_id, "display_name": display},
            }
        )
    if name == "session.resume":
        session = session_for(state, args.get("token"))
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
        if token not in state["sessions"]:
            return error("unauthorized", "invalid session token")
        state["sessions"].pop(token)
        save_state(state)
        return ok({"revoked": True})
    if name == "world.seats":
        return ok(
            {
                "world_id": args.get("world_id"),
                "seats": [
                    {
                        "world_id": "w1",
                        "club_id": "c1",
                        "club_name": "Atlético Cañón",
                        "club_short_name": "Cañón",
                        "status": "open",
                        "manager_session_id": None,
                        "claimed_at": None,
                        "version": 1,
                    }
                ],
            }
        )
    if name == "clubs.claim":
        session = session_for(state, args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        return ok(
            {
                "world_id": args.get("world_id"),
                "seat": {
                    "world_id": "w1",
                    "club_id": args.get("club_id"),
                    "status": "human",
                    "manager_session_id": session["session_id"],
                    "claimed_at": "2026-12-10T00:00:00Z",
                    "version": int(args.get("expected_version") or 0) + 1,
                },
            }
        )
    if name in ("host.acquire", "host.renew", "host.release"):
        session = session_for(state, args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = state["leases"].get(world_id)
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
            state["leases"][world_id] = {
                "world_id": world_id,
                "owner_session_id": session["session_id"],
                "epoch": epoch,
                "expires_at": "2026-12-10T00:00:30Z",
            }
            save_state(state)
            return ok(state["leases"][world_id])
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
            save_state(state)
            return ok(lease)
        state["leases"].pop(world_id)
        save_state(state)
        return ok({"released": True})
    if name == "world.train":
        return training(state, args)
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0TR",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""


FAKE_AI_CONTRACTS_SERVER = """
import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"
STATE_PATH = sys.argv[2] if len(sys.argv) > 2 else ""

CLUBS = {"c1": "Atlético Cañón", "c2": "Deportivo Nopal", "c9": "Real Volcán"}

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


def default_state():
    return {
        "sessions": {},
        "seats": {
            "w1": [
                {
                    "world_id": "w1",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "club_short_name": "Cañón",
                    "status": "open",
                    "manager_session_id": None,
                    "claimed_at": None,
                    "version": 1,
                },
                {
                    "world_id": "w1",
                    "club_id": "c2",
                    "club_name": "Deportivo Nopal",
                    "club_short_name": "Nopal",
                    "status": "human",
                    "manager_session_id": "s-other",
                    "claimed_at": "2026-12-10T00:00:00Z",
                    "version": 2,
                },
            ]
        },
        "leases": {},
        "players": {
            "p1": {
                "id": "p1",
                "name": "Juan Pérez",
                "position": "GK",
                "age": 24,
                "ability": 84,
                "potential": 88,
                "wage_cents": 110000000,
                "years_remaining": 2,
                "club_id": "c1",
            },
            "p3": {
                "id": "p3",
                "name": "Diego Cruz",
                "position": "DF",
                "age": 34,
                "ability": 62,
                "potential": 62,
                "wage_cents": 50000000,
                "years_remaining": 1,
                "club_id": "c1",
            },
        },
        "contracts_done": False,
    }


MEMORY_STATE = default_state()


def load_state():
    if not STATE_PATH:
        return MEMORY_STATE
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        return state if isinstance(state, dict) else default_state()
    except (OSError, ValueError):
        return default_state()


def save_state(state):
    if not STATE_PATH:
        return
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temp, STATE_PATH)


def ok(result):
    return {"ok": True, "result": result}


def error(code, message, details=None):
    inner = {"code": code, "message": message}
    if details is not None:
        inner["details"] = details
    return {"ok": False, "error": inner}


def session_for(state, token):
    return state["sessions"].get(token)


def wire_player(player):
    return {
        "id": player["id"],
        "name": player["name"],
        "position": player["position"],
        "age": player["age"],
        "ability": player["ability"],
        "potential": player["potential"],
        "wage_cents": player["wage_cents"],
        "years_remaining": player["years_remaining"],
    }


def squad_rows(state, club_id):
    return [
        player
        for player in state["players"].values()
        if player["club_id"] == club_id
    ]


def annual_wages(state, club_id):
    return sum(
        player["wage_cents"] for player in squad_rows(state, club_id)
    )


def finances(state, args):
    club_id = args.get("club_id", "c1")
    return ok(
        {
            "world_id": args.get("world_id", "w1"),
            "club_id": club_id,
            "season_id": args.get("season_id") or "s1",
            "budget_cents": 26095438236,
            "wage_budget_cents": 57800000000,
            "annual_wage_cents": annual_wages(state, club_id),
            "entries": [],
            "totals": {
                "matchday": 0,
                "wages": 0,
                "transfer": 0,
                "prize": 0,
                "other": 0,
                "net": 0,
            },
        }
    )


def ai_contracts(state, args):
    session = session_for(state, args.get("token"))
    if session is None:
        return error("unauthorized", "invalid session token")

    if MODE == "invalid_args":
        return error("invalid_args", "`max_moves` must be between 1 and 50")
    if MODE == "lease_held":
        return error(
            "lease_held",
            "world lease is held by another session",
            {
                "world_id": args.get("world_id"),
                "owner_session_id": "s-other",
                "epoch": 3,
                "expires_at": "2026-12-10T00:00:30Z",
            },
        )
    if MODE == "unauthorized":
        return error("unauthorized", "host lease required")
    if MODE == "not_found":
        return error("not_found", "season not found")

    world_id = args.get("world_id")
    lease = state["leases"].get(world_id)
    if lease is None or lease["owner_session_id"] != session["session_id"]:
        return error("unauthorized", "host lease required")

    if state["contracts_done"]:
        return ok({"renewals": [], "releases": [], "clubs_changed": 0})

    player = state["players"]["p1"]
    old_wage = player["wage_cents"]
    old_years = player["years_remaining"]
    player["wage_cents"] = 120000000
    player["years_remaining"] = 4

    released = state["players"]["p3"]
    released_wage = released["wage_cents"]
    released_years = released["years_remaining"]
    released["club_id"] = None
    released["wage_cents"] = 0
    released["years_remaining"] = 0

    state["contracts_done"] = True
    save_state(state)
    return ok(
        {
            "renewals": [
                {
                    "club_id": "c1",
                    "club_name": CLUBS["c1"],
                    "player_id": "p1",
                    "player_name": player["name"],
                    "old_wage_cents": old_wage,
                    "new_wage_cents": player["wage_cents"],
                    "old_years_remaining": old_years,
                    "new_years_remaining": player["years_remaining"],
                }
            ],
            "releases": [
                {
                    "club_id": "c1",
                    "club_name": CLUBS["c1"],
                    "player_id": "p3",
                    "player_name": released["name"],
                    "old_wage_cents": released_wage,
                    "old_years_remaining": released_years,
                    "reason": "aging veteran",
                }
            ],
            "clubs_changed": 1,
        }
    )


def respond(name, args):
    state = load_state()

    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok(
            {
                "worlds": [
                    {
                        "id": "w1",
                        "name": "Live World",
                        "status": "lobby",
                        "created_at": "2026-12-10T00:00:00Z",
                    }
                ]
            }
        )
    if name == "season.list":
        return ok(
            {
                "seasons": [
                    {
                        "id": "s1",
                        "world_id": "w1",
                        "competition_id": "c1",
                        "edition_id": "e1",
                        "name": "2026-27",
                        "status": "running",
                        "seed": 7,
                        "starts_on": "2026-08-01",
                        "ends_on": "2027-05-01",
                    }
                ]
            }
        )
    if name == "league.table":
        return ok({"world_id": "w1", "season_id": "s1", "rows": TABLE})
    if name == "season.summary":
        return ok(
            {
                "season": {"id": "s1", "name": "2026-27"},
                "champion": TABLE[0],
                "matches_played": 17,
                "total_goals": 42,
                "counts": {"clubs": 3, "players": len(state["players"])},
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": CLUBS.get(club_id, "Unknown"),
                    "stadium": "Estadio AI Contracts",
                },
                "players": [
                    wire_player(player)
                    for player in squad_rows(state, club_id)
                ],
            }
        )
    if name == "transfers.list":
        return ok({"transfers": []})
    if name == "clubs.finances":
        return finances(state, args)
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": "w1",
                "season_id": "s1",
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "session.create":
        display = str(args.get("display_name") or "").strip()
        password = str(args.get("password") or "")
        if not display or len(display) > 64:
            return error("invalid_args", "`display_name` must be 1-64 characters")
        if len(password) < 8:
            return error("invalid_args", "`password` must be at least 8 characters")
        session_id = "s-" + display.lower().replace(" ", "-")
        token = "tok-" + session_id
        state["sessions"][token] = {
            "session_id": session_id,
            "display_name": display,
        }
        save_state(state)
        return ok(
            {
                "session_id": session_id,
                "token": token,
                "expires_at": "2026-12-11T00:00:00Z",
                "account": {"id": "a-" + session_id, "display_name": display},
            }
        )
    if name == "session.resume":
        session = session_for(state, args.get("token"))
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
        if token not in state["sessions"]:
            return error("unauthorized", "invalid session token")
        state["sessions"].pop(token)
        save_state(state)
        return ok({"revoked": True})
    if name == "world.seats":
        world_id = args.get("world_id")
        return ok(
            {
                "world_id": world_id,
                "seats": state["seats"].get(world_id, []),
            }
        )
    if name == "clubs.claim":
        session = session_for(state, args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        club_id = args.get("club_id")
        seats = state["seats"].get(world_id)
        if seats is None:
            return error("not_found", "world not found")
        seat = next((s for s in seats if s["club_id"] == club_id), None)
        if seat is None:
            return error("not_found", "seat not found")
        if seat["status"] == "human" or args.get("expected_version") != seat["version"]:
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
        save_state(state)
        return ok({"world_id": world_id, "seat": seat})
    if name in ("host.acquire", "host.renew", "host.release"):
        session = session_for(state, args.get("token"))
        if session is None:
            return error("unauthorized", "invalid session token")
        world_id = args.get("world_id")
        lease = state["leases"].get(world_id)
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
            state["leases"][world_id] = {
                "world_id": world_id,
                "owner_session_id": session["session_id"],
                "epoch": epoch,
                "expires_at": "2026-12-10T00:00:30Z",
            }
            save_state(state)
            return ok(state["leases"][world_id])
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
            save_state(state)
            return ok(lease)
        state["leases"].pop(world_id)
        save_state(state)
        return ok({"released": True})
    if name == "world.ai_contracts":
        return ai_contracts(state, args)
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AC",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""


FAKE_SEARCH_SERVER = """
import json
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"

WORLDS = [
    {
        "id": "w1",
        "name": "Scout World",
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
        "status": "running",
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

# id, name, position, club_id, ability, potential, age, wage_cents
ROWS = [
    ("p01", "Luis Ramírez", "forward", "c2", 91, 93, 27, 3400000),
    ("p02", "Ana Keeper", "goalkeeper", "c1", 88, 90, 24, 1200000),
    ("p03", "Diego Cruz", "defender", "c1", 86, 88, 26, 800000),
    ("p04", "Mateo Libre", "midfielder", None, 84, 89, 22, 0),
    ("p05", "César Muro", "defender", "c9", 83, 85, 28, 900000),
    ("p06", "Hugo Motor", "midfielder", "c1", 82, 84, 27, 1100000),
    ("p07", "Mateo Gol", "forward", "c9", 81, 86, 25, 1500000),
    ("p08", "Iker Pase", "midfielder", "c2", 80, 82, 29, 1000000),
    ("p09", "Javier Enganche", "midfielder", "c1", 79, 90, 22, 800000),
    ("p10", "Néstor Punta", "forward", "c2", 78, 80, 28, 1400000),
    ("p11", "Óscar Área", "forward", "c9", 77, 88, 24, 1200000),
    ("p12", "Pablo Recurso", "forward", None, 76, 91, 21, 0),
    ("p13", "Kevin Quite", "midfielder", "c1", 75, 78, 26, 750000),
    ("p14", "Luis Contención", "defender", "c9", 74, 75, 31, 700000),
    ("p15", "Emiliano Corte", "defender", "c1", 73, 74, 30, 800000),
    ("p16", "Fernando Lado", "defender", "c2", 72, 86, 23, 700000),
    ("p17", "Gael Cierre", "defender", "c1", 71, 80, 25, 650000),
    ("p18", "Beto Suplente", "goalkeeper", "c1", 70, 78, 24, 500000),
    ("p19", "Franco Arquero", "goalkeeper", "c2", 69, 77, 29, 500000),
    ("p20", "Mateo Libre II", "midfielder", None, 68, 80, 19, 0),
    ("p21", "Bruno Portero", "goalkeeper", "c9", 67, 75, 33, 450000),
    ("p22", "Iván Lateral", "defender", "c9", 66, 74, 28, 400000),
    ("p23", "Leo Enlace", "midfielder", "c2", 65, 79, 20, 350000),
    ("p24", "Raúl Frente", "forward", "c1", 64, 76, 32, 300000),
    ("p25", "Tito Reserva", "goalkeeper", None, 63, 72, 18, 0),
]

PLAYERS = [
    {
        "id": row[0],
        "name": row[1],
        "position": row[2],
        "club_id": row[3],
        "ability": row[4],
        "potential": row[5],
        "age": row[6],
        "wage_cents": row[7],
        "years_remaining": 0 if row[3] is None else 2,
    }
    for row in ROWS
]

TABLE = [
    {
        "position": 1,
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
    {
        "position": 2,
        "club_id": "c2",
        "club_name": "Deportivo Nopal",
        "played": 17,
        "won": 11,
        "drawn": 3,
        "lost": 3,
        "goals_for": 33,
        "goals_against": 20,
        "points": 36,
    },
]

FINANCES = {
    "world_id": "w1",
    "club_id": "c1",
    "season_id": "s1",
    "budget_cents": 50000000000,
    "wage_budget_cents": 20000000000,
    "annual_wage_cents": 5000000000,
    "entries": [],
    "totals": {
        "matchday": 0,
        "wages": 0,
        "transfer": 0,
        "prize": 0,
        "other": 0,
        "net": 0,
    },
}

TRANSFERS = [
    {
        "id": "t0",
        "world_id": "w1",
        "season_id": "s1",
        "player_id": "p24",
        "player_name": "Raúl Frente",
        "from_club_id": None,
        "from_club_name": None,
        "to_club_id": "c1",
        "to_club_name": "Atlético Cañón",
        "fee_cents": 0,
        "wage_cents": 300000,
        "created_at": "2026-12-01T00:00:00Z",
    }
]


def error(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def ok(result):
    return {"ok": True, "result": result}


def asking_price(player):
    if player["club_id"] is None:
        return 0
    return player["wage_cents"] * 10


def search_row(player):
    club_id = player["club_id"]
    return {
        "player_id": player["id"],
        "name": player["name"],
        "position": player["position"],
        "ability": player["ability"],
        "potential": player["potential"],
        "age": player["age"],
        "club_id": club_id,
        "club_name": CLUBS.get(club_id) if club_id else None,
        "wage_cents": player["wage_cents"],
        "years_remaining": player["years_remaining"],
        "asking_price_cents": asking_price(player),
        "free_agent": club_id is None,
    }


def matches(player, args):
    query = str(args.get("query") or "").strip().lower()
    if query and query not in player["name"].lower():
        return False
    club_id = args.get("club_id")
    if club_id and player["club_id"] != club_id:
        return False
    position = str(args.get("position") or "").strip().lower()
    aliases = {
        "gk": "goalkeeper",
        "df": "defender",
        "mf": "midfielder",
        "fw": "forward",
    }
    position = aliases.get(position, position)
    if position and player["position"] != position:
        return False
    if args.get("min_ability") is not None:
        if player["ability"] < int(args["min_ability"]):
            return False
    if args.get("max_ability") is not None:
        if player["ability"] > int(args["max_ability"]):
            return False
    if args.get("min_potential") is not None:
        if player["potential"] < int(args["min_potential"]):
            return False
    if args.get("max_age") is not None:
        if player["age"] > int(args["max_age"]):
            return False
    free_agents = args.get("free_agents")
    if free_agents is not None:
        is_free = player["club_id"] is None
        if bool(free_agents) != is_free:
            return False
    return True


def search_players(args):
    if MODE == "db_down":
        return error("database_unavailable", "database is down")
    if MODE == "invalid_args":
        return error("invalid_args", "`limit` must be between 1 and 50")
    if MODE == "not_found":
        return error("not_found", "world not found")

    world_id = args.get("world_id")
    if world_id != "w1":
        return error("not_found", "world not found")

    matched = [player for player in PLAYERS if matches(player, args)]

    sort = str(args.get("sort") or "ability")
    reverse = str(args.get("order") or "desc").lower() != "asc"
    keys = {
        "ability": lambda player: player["ability"],
        "potential": lambda player: player["potential"],
        "age": lambda player: player["age"],
        "name": lambda player: player["name"],
        "wage": lambda player: player["wage_cents"],
    }
    key = keys.get(sort, keys["ability"])
    matched.sort(key=lambda player: (key(player), player["id"]),
                 reverse=reverse)

    limit = int(args.get("limit") or 20)
    limit = max(1, min(limit, 50))
    offset = max(0, int(args.get("offset") or 0))
    page = matched[offset:offset + limit]
    return ok(
        {
            "world_id": world_id,
            "total": len(matched),
            "players": [search_row(player) for player in page],
        }
    )


def squad_rows(club_id):
    return [
        {
            "id": player["id"],
            "name": player["name"],
            "position": player["position"],
            "age": player["age"],
            "ability": player["ability"],
            "potential": player["potential"],
            "wage_cents": player["wage_cents"],
            "years_remaining": player["years_remaining"],
        }
        for player in PLAYERS
        if player["club_id"] == club_id
    ]


def respond(name, args):
    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok({"worlds": WORLDS})
    if name == "season.list":
        return ok({"seasons": SEASONS})
    if name == "league.table":
        return ok({"world_id": "w1", "season_id": "s1", "rows": TABLE})
    if name == "season.summary":
        return ok(
            {
                "season": {"id": "s1", "name": "2026-27"},
                "champion": TABLE[0],
                "matches_played": 17,
                "total_goals": 42,
                "counts": {"clubs": 3, "players": len(PLAYERS)},
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": CLUBS.get(club_id, "Unknown"),
                    "stadium": "Estadio Scout",
                },
                "players": squad_rows(club_id),
            }
        )
    if name == "clubs.finances":
        result = dict(FINANCES)
        result["world_id"] = args.get("world_id", "w1")
        result["club_id"] = args.get("club_id", "c1")
        result["season_id"] = args.get("season_id") or "s1"
        return ok(result)
    if name == "transfers.list":
        return ok({"transfers": TRANSFERS})
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": "w1",
                "season_id": "s1",
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    if name == "players.search":
        return search_players(args)
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0SC",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""

FAKE_HISTORY_SERVER = """
import json
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "ok"

WORLDS = [
    {
        "id": "w1",
        "name": "Liga MX",
        "status": "running",
        "created_at": "2026-12-10T00:00:00Z",
    }
]

SEASONS = [
    {
        "id": "s4",
        "world_id": "w1",
        "competition_id": "mx",
        "edition_id": "e4",
        "name": "2029-30",
        "status": "running",
        "seed": 19,
        "starts_on": "2029-08-01",
        "ends_on": "2030-05-01",
    },
    {
        "id": "s3",
        "world_id": "w1",
        "competition_id": "mx",
        "edition_id": "e3",
        "name": "2028-29",
        "status": "finished",
        "seed": 17,
        "starts_on": "2028-08-01",
        "ends_on": "2029-05-01",
    },
    {
        "id": "s2",
        "world_id": "w1",
        "competition_id": "mx",
        "edition_id": "e2",
        "name": "2027-28",
        "status": "finished",
        "seed": 13,
        "starts_on": "2027-08-01",
        "ends_on": "2028-05-01",
    },
    {
        "id": "s1",
        "world_id": "w1",
        "competition_id": "mx",
        "edition_id": "e1",
        "name": "2026-27",
        "status": "finished",
        "seed": 11,
        "starts_on": "2026-08-01",
        "ends_on": "2027-05-01",
    },
]

SUMMARIES = {
    "s4": {
        "season": SEASONS[0],
        "champion": None,
        "matches_played": 34,
        "total_goals": 90,
        "counts": {"clubs": 2, "players": 40},
    },
    "s3": {
        "season": SEASONS[1],
        "champion": {"id": "c9", "name": "Real Volcán"},
        "matches_played": 153,
        "total_goals": 401,
        "counts": {"clubs": 18, "players": 360},
        "awards": {
            "top_scorers": [
                {
                    "player_id": "p2",
                    "player_name": "Luis Ramírez",
                    "club_id": "c9",
                    "club_name": "Real Volcán",
                    "goals": 27,
                },
                {
                    "player_id": "p5",
                    "player_name": "Mateo Sol",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "goals": 24,
                },
                {
                    "player_id": "p4",
                    "player_name": "Diego Cruz",
                    "club_id": "c9",
                    "club_name": "Real Volcán",
                    "goals": 21,
                },
                {
                    "player_id": "p6",
                    "player_name": "Iván Nopal",
                    "club_id": "c2",
                    "club_name": "Deportivo Nopal",
                    "goals": 19,
                },
                {
                    "player_id": "p9",
                    "player_name": "Raúl Volcán",
                    "club_id": "c9",
                    "club_name": "Real Volcán",
                    "goals": 18,
                },
                {
                    "player_id": "p10",
                    "player_name": "Sexto Goleador",
                    "club_id": "c2",
                    "club_name": "Deportivo Nopal",
                    "goals": 12,
                },
            ],
            "top_assists": [
                {
                    "player_id": "p7",
                    "player_name": "Ana Keeper",
                    "club_id": "c9",
                    "club_name": "Real Volcán",
                    "assists": 18,
                },
                {
                    "player_id": "p8",
                    "player_name": "Mateo Sol",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "assists": 15,
                },
                {
                    "player_id": "p11",
                    "player_name": "Hugo Cañón",
                    "club_id": "c1",
                    "club_name": "Atlético Cañón",
                    "assists": 12,
                },
                {
                    "player_id": "p12",
                    "player_name": "Nico Nopal",
                    "club_id": "c2",
                    "club_name": "Deportivo Nopal",
                    "assists": 11,
                },
                {
                    "player_id": "p13",
                    "player_name": "Tavo Volcán",
                    "club_id": "c9",
                    "club_name": "Real Volcán",
                    "assists": 9,
                },
            ],
            "mvp": {
                "player_id": "p2",
                "player_name": "Luis Ramírez",
                "club_id": "c9",
                "club_name": "Real Volcán",
                "goals": 27,
                "assists": 9,
                "score": 148.5,
            },
        },
    },
    "s2": {
        "season": SEASONS[2],
        "champion": {"id": "c1", "name": "Atlético Cañón"},
        "matches_played": 153,
        "total_goals": 388,
        "counts": {"clubs": 18, "players": 360},
        "awards": {
            "top_scorers": [
                {
                    "player_id": "p14",
                    "player_name": "Veterano Nopal",
                    "club_id": "c2",
                    "club_name": "Deportivo Nopal",
                    "goals": 30,
                }
            ],
            "top_assists": [],
            "mvp": None,
        },
    },
    "s1": {
        "season": SEASONS[3],
        "champion": {"id": "c9", "name": "Real Volcán"},
        "matches_played": 153,
        "total_goals": 412,
        "counts": {"clubs": 18, "players": 360},
    },
}

TABLE = [
    {
        "position": 1,
        "club_id": "c9",
        "club_name": "Real Volcán",
        "played": 34,
        "won": 21,
        "drawn": 7,
        "lost": 6,
        "goals_for": 61,
        "goals_against": 29,
        "points": 70,
    },
    {
        "position": 2,
        "club_id": "c1",
        "club_name": "Atlético Cañón",
        "played": 34,
        "won": 18,
        "drawn": 8,
        "lost": 8,
        "goals_for": 55,
        "goals_against": 35,
        "points": 62,
    },
]

PLAYERS = [
    {
        "id": "p1",
        "name": "Juan Pérez",
        "position": "GK",
        "age": 30,
        "ability": 80,
        "potential": 85,
        "wage_cents": 1200000,
        "years_remaining": 2,
    }
]


def ok(result):
    return {"ok": True, "result": result}


def error(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def respond(name, args):
    if name == "system.ping":
        return ok({"pong": True})
    if name == "world.list":
        return ok({"worlds": WORLDS})
    if name == "season.list":
        if MODE == "empty":
            return ok({"seasons": []})
        return ok({"seasons": SEASONS})
    if name == "season.summary":
        season_id = args.get("season_id")
        if MODE == "not_found" and season_id == "s2":
            return error("not_found", "season deleted after listing")
        if MODE == "db_down" and season_id == "s3":
            return error("database_unavailable", "database is down")
        summary = SUMMARIES.get(season_id, SUMMARIES["s1"])
        if MODE == "empty_awards":
            summary = {
                key: value
                for key, value in summary.items()
                if key != "awards"
            }
        return ok(summary)
    if name == "league.table":
        return ok(
            {
                "world_id": "w1",
                "season_id": args.get("season_id", "s4"),
                "rows": TABLE,
            }
        )
    if name == "clubs.squad":
        club_id = args.get("club_id", "c1")
        names = {"c1": "Atlético Cañón", "c9": "Real Volcán"}
        return ok(
            {
                "club": {
                    "id": club_id,
                    "name": names.get(club_id, "Unknown"),
                    "stadium": "Estadio Histórico",
                },
                "players": PLAYERS,
            }
        )
    if name == "transfers.list":
        return ok({"transfers": []})
    if name == "clubs.finances":
        return ok(
            {
                "world_id": "w1",
                "club_id": args.get("club_id", "c1"),
                "season_id": args.get("season_id"),
                "budget_cents": 0,
                "wage_budget_cents": 0,
                "annual_wage_cents": 0,
                "entries": [],
                "totals": {},
            }
        )
    if name == "liguilla.bracket":
        return ok(
            {
                "world_id": "w1",
                "season_id": args.get("season_id", "s4"),
                "bracket": {"champion": "", "rounds": []},
                "digest": "",
                "created_at": "",
            }
        )
    return error("unknown_name", "unknown request: " + str(name))


for line in sys.stdin:
    envelope = json.loads(line)
    body = envelope["body"]
    result = respond(body["name"], body.get("args", {}))
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0HI",
        "type": "response",
        "body": {"reply_to": envelope["id"], **result},
    }
    print(json.dumps(response), flush=True)
"""
