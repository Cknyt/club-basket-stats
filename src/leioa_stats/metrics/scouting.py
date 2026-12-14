"""Explorador de jugadores de toda la liga para captación y confección de plantilla."""

import pandas as pd

from leioa_stats.format import display_name
from leioa_stats.metrics.advanced import player_usage
from leioa_stats.metrics.basic import player_season
from leioa_stats.metrics.league import player_profiles


def league_player_explorer(
    tables: dict[str, pd.DataFrame], min_minutes: float = 60.0
) -> pd.DataFrame:
    """Tabla unificada de jugadores de la liga con volumen, eficiencia y perfil."""
    players = tables["players"]
    teams = tables["teams"]
    shots = tables["shots"]
    if players.empty:
        return pd.DataFrame()
    rows = []
    for team in sorted(players["team"].unique()):
        season = (
            player_season(players, team)
            .join(player_usage(players, teams, team))
            .join(player_profiles(players, shots, team).drop(columns="TCA"))
        )
        season = season[season["MIN"] >= min_minutes]
        if season.empty:
            continue
        for player, r in season.iterrows():
            mins = max(float(r["MIN"]), 1e-6)
            rows.append(
                {
                    "Jugador": display_name(player),
                    "Equipo": display_name(team),
                    "PJ": int(r["PJ"]),
                    "MIN/PJ": round(float(r["MIN/PJ"]), 1),
                    "PTS/PJ": round(float(r["PTS/PJ"]), 1),
                    "TS%": round(float(r["TS%"]), 1) if pd.notna(r["TS%"]) else float("nan"),
                    "USO%": round(float(r["USO%"]), 1),
                    "T3A/40": round(40 * float(r["T3A"]) / mins, 1),
                    "T3%": round(float(r["T3%"]), 1) if pd.notna(r["T3%"]) else float("nan"),
                    "RT/40": round(40 * float(r["RT"]) / mins, 1),
                    "AS/40": round(40 * float(r["AS"]) / mins, 1),
                    "PER/40": round(40 * float(r["PER"]) / mins, 1),
                    "Perfil": r["Perfil"],
                }
            )
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).set_index("Jugador")
    return df.sort_values("PTS/PJ", ascending=False)
