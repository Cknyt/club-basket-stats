import json
from pathlib import Path

import pandas as pd

from leioa_stats.club import TeamConfig, club_overview, load_club_config
from leioa_stats.metrics.scouting import league_player_explorer
from leioa_stats.parse import build_tables


def test_load_club_config_default_and_file(tmp_path: Path):
    default = load_club_config(tmp_path / "missing.json")
    assert len(default) == 1
    assert default[0].team_name == "LEIOA SBT"

    cfg_file = tmp_path / "club.json"
    cfg_file.write_text(
        json.dumps(
            [
                {
                    "name": "Senior A",
                    "group_id": 2876,
                    "team_name": "LEIOA SBT",
                    "slug": "senior-a",
                    "category": "1ª Masculina",
                },
                {
                    "name": "Senior B",
                    "group_id": 2877,
                    "team_name": "LEIOA SBT B",
                    "slug": "senior-b",
                    "category": "2ª Masculina",
                },
            ]
        ),
        encoding="utf-8",
    )
    loaded = load_club_config(cfg_file)
    assert len(loaded) == 2
    assert loaded[1].slug == "senior-b"


def test_club_overview_and_scouting_explorer(tmp_path: Path):
    import shutil

    (tmp_path / "matches.json").write_text(
        json.dumps(
            [
                {
                    "id": "99138",
                    "round": 1,
                    "local": "LEIOA SBT",
                    "visitor": "EASO BASKET",
                    "local_score": 76,
                    "visitor_score": 70,
                }
            ]
        ),
        encoding="utf-8",
    )
    shutil.copytree(Path("tests/fixtures/99138"), tmp_path / "matches" / "99138")
    tables = build_tables(tmp_path)
    cfg = TeamConfig("Leioa SBT", 2876, "LEIOA SBT", "leioa-sbt", "1ª Masculina")
    overview = club_overview([(cfg, tables["teams"])])
    assert "Leioa SBT" in overview.index
    assert list(overview.columns) == [
        "Categoría",
        "PJ",
        "Balance",
        "ORtg",
        "DRtg",
        "NETO",
        "eFG%",
        "PER%",
    ]

    explorer = league_player_explorer(tables, min_minutes=0)
    assert not explorer.empty
    assert "Perfil" in explorer.columns
    assert isinstance(explorer, pd.DataFrame)
