import json
from pathlib import Path

import pandas as pd

from leioa_stats.backtest import backtest_forecast
from leioa_stats.metrics.lineups import player_on_off_factors, stint_rows
from leioa_stats.metrics.possessions import possession_rows, possession_summary
from leioa_stats.metrics.seasons import roster_continuity
from leioa_stats.metrics.shots import shot_quality_summary, side_asymmetry
from leioa_stats.parse import build_tables

FIXTURE_99138 = Path(__file__).parent / "fixtures" / "99138"


def test_possessions_and_on_off_factors_on_fixture():
    stats = json.loads((FIXTURE_99138 / "stats.json").read_text(encoding="utf-8"))
    moves = json.loads((FIXTURE_99138 / "moves.json").read_text(encoding="utf-8"))
    match = {"id": "99138", "round": 1, "local": "LEIOA SBT", "visitor": "EASO BASKET"}
    poss = pd.DataFrame(possession_rows(match, stats, moves))
    assert not poss.empty
    summary = possession_summary(poss, "LEIOA SBT")
    assert "Total PBP" in summary.index
    assert "Estático" in summary.index
    stints = pd.DataFrame(stint_rows(match, stats, moves, "LEIOA SBT"))
    factors = player_on_off_factors(stints)
    assert list(factors.columns) == [
        "MIN",
        "Ritmo dif.",
        "PER% dif.",
        "RO/100 dif.",
        "RO rival/100 dif.",
    ]


def test_shot_quality_and_sides():
    shots = pd.DataFrame(
        [
            {"x": 8.0, "y": 20.0, "value": 2, "made": True},
            {"x": 8.0, "y": 20.0, "value": 2, "made": False},
            {"x": 28.0, "y": 80.0, "value": 3, "made": True},
            {"x": 28.0, "y": 50.0, "value": 3, "made": False},
        ]
    )
    quality = shot_quality_summary(shots)
    assert quality["TCA"] == 4
    assert quality["eFG%"] == quality["xEFG%"]
    sides = side_asymmetry(shots)
    assert "Derecha" in sides.index
    assert "Izquierda" in sides.index


def test_roster_continuity_and_forecast_backtest():
    prev = pd.DataFrame(
        [
            {"team": "A", "player_id": "u1", "MIN": 30},
            {"team": "A", "player_id": "u2", "MIN": 10},
        ]
    )
    curr = pd.DataFrame([{"team": "A", "player_id": "u1", "MIN": 25}])
    assert roster_continuity(prev, curr, "A") == 75.0

    hist_2511 = Path("data/raw/history/2511")
    if hist_2511.exists():
        teams = build_tables(hist_2511)["teams"]
        res = backtest_forecast(teams, start_round=10)
        assert res["partidos"] > 0
        assert res["Acierto %"] > 50
