import json
from pathlib import Path

import pandas as pd

from leioa_stats.metrics.lineups import stint_rows
from leioa_stats.metrics.runs import key_runs
from leioa_stats.metrics.splits import away_absences, home_away_split, recent_role_changes

FIXTURE_99138 = Path(__file__).parent / "fixtures" / "99138"


def _teams_df() -> pd.DataFrame:
    rows = []
    # 2 partidos en casa (ganados) y 2 fuera (perdidos) para A.
    games = [
        ("m1", 1, True, 80, 65),
        ("m2", 2, True, 75, 70),
        ("m3", 3, False, 60, 78),
        ("m4", 4, False, 62, 74),
    ]
    for mid, rnd, home, pts_a, pts_b in games:
        for team, opp, is_home, pts in (("A", "B", home, pts_a), ("B", "A", not home, pts_b)):
            rows.append(
                {
                    "match_id": mid,
                    "round": rnd,
                    "team": team,
                    "opponent": opp,
                    "home": is_home,
                    "game_minutes": 40,
                    "PTS": pts,
                    "T1M": 10,
                    "T1A": 15,
                    "T2M": 20,
                    "T2A": 40,
                    "T3M": 6,
                    "T3A": 20,
                    "RO": 8,
                    "RD": 22,
                    "PER": 12,
                }
            )
    return pd.DataFrame(rows)


def test_home_away_split():
    split = home_away_split(_teams_df(), "A")
    assert list(split.index) == ["En casa", "Fuera"]
    assert split.loc["En casa", "V"] == 2
    assert split.loc["Fuera", "D"] == 2
    assert split.loc["En casa", "NETO"] > split.loc["Fuera", "NETO"]


def test_away_absences_and_role_changes():
    rows = []
    for rnd in range(1, 7):
        home = rnd % 2 == 1
        # P1 juega siempre en casa (1, 3, 5) y nunca fuera (2, 4, 6).
        if home:
            rows.append(
                {
                    "match_id": f"m{rnd}",
                    "round": rnd,
                    "team": "A",
                    "home": home,
                    "player": "P1",
                    "MIN": 20,
                    "T2A": 4,
                    "T3A": 2,
                }
            )
        # P2 sube de 10 min / 2 tiros en J1-J3 a 25 min / 7 tiros en J4-J6.
        rows.append(
            {
                "match_id": f"m{rnd}",
                "round": rnd,
                "team": "A",
                "home": home,
                "player": "P2",
                "MIN": 10 if rnd <= 3 else 25,
                "T2A": 1 if rnd <= 3 else 4,
                "T3A": 1 if rnd <= 3 else 3,
            }
        )
    df = pd.DataFrame(rows)
    absences = away_absences(df, "A")
    assert len(absences) == 1
    assert absences[0]["player"] == "P1"
    changes = recent_role_changes(df, "A", last_n=3)
    assert len(changes) == 1
    assert changes[0]["player"] == "P2"
    assert changes[0]["direction"] == "sube"


def test_key_runs_on_fixture():
    stats = json.loads((FIXTURE_99138 / "stats.json").read_text(encoding="utf-8"))
    moves = json.loads((FIXTURE_99138 / "moves.json").read_text(encoding="utf-8"))
    match = {"id": "99138", "round": 1, "local": "LEIOA SBT", "visitor": "EASO BASKET"}
    stints = pd.DataFrame(stint_rows(match, stats, moves, "LEIOA SBT"))
    runs = key_runs(stats, moves, stints, "LEIOA SBT")
    assert runs
    assert all(r["margin"] >= 6 for r in runs)
    assert all(r["start"] and r["end"] for r in runs)
