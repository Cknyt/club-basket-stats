"""Configuración multi-equipo del club y resumen transversal para Dirección Deportiva."""

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from leioa_stats.download import GROUP_ID, TEAM_NAME
from leioa_stats.metrics.league import league_table


@dataclass(frozen=True)
class TeamConfig:
    """Configuración de un equipo del club dentro de basketbasko.com."""

    name: str
    group_id: int
    team_name: str
    slug: str
    category: str = ""


DEFAULT_CONFIG = TeamConfig(
    name="Leioa SBT",
    group_id=GROUP_ID,
    team_name=TEAM_NAME,
    slug="leioa-sbt",
    category="1ª División Masculina",
)


def load_club_config(path: Path = Path("club.json")) -> list[TeamConfig]:
    """Lee la lista de equipos del club desde `club.json`, o devuelve el equipo por defecto."""
    if not path.exists():
        return [DEFAULT_CONFIG]
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [TeamConfig(**item) for item in raw]


def club_overview(entries: list[tuple[TeamConfig, pd.DataFrame]]) -> pd.DataFrame:
    """Tabla transversal de Dirección Deportiva con los indicadores clave de cada equipo."""
    rows = []
    for cfg, teams_df in entries:
        if teams_df.empty:
            continue
        table = league_table(teams_df)
        if cfg.team_name not in table.index:
            continue
        r = table.loc[cfg.team_name]
        rows.append(
            {
                "Equipo": cfg.name,
                "Categoría": cfg.category or "–",
                "PJ": int(r["PJ"]),
                "Balance": f"{int(r['V'])}-{int(r['D'])}",
                "ORtg": r["ORtg"],
                "DRtg": r["DRtg"],
                "NETO": r["NETO"],
                "eFG%": r["eFG%"],
                "PER%": r["PER%"],
            }
        )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).set_index("Equipo")
