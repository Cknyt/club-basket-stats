"""Splits local/visitante, disponibilidad en desplazamientos y cambios de rol recientes."""

import pandas as pd

from leioa_stats.metrics.advanced import four_factors, ratings, team_games


def home_away_split(teams: pd.DataFrame, team: str) -> pd.DataFrame:
    """Rendimiento del equipo en casa frente a fuera de casa."""
    games = team_games(teams)
    own = games[games["team"] == team]
    rows = {}
    for is_home, label in ((True, "En casa"), (False, "Fuera")):
        sub = own[own["home"] == is_home]
        if sub.empty:
            continue
        n = len(sub)
        wins = int((sub["PTS"] > sub["PTS_opp"]).sum())
        r = ratings(sub)
        ff = four_factors(sub)
        rows[label] = {
            "PJ": n,
            "V": wins,
            "D": n - wins,
            "PTS/PJ": round(sub["PTS"].mean(), 1),
            "Encajados/PJ": round(sub["PTS_opp"].mean(), 1),
            "RITMO": round(r["RITMO"], 1),
            "ORtg": round(r["ORtg"], 1),
            "DRtg": round(r["DRtg"], 1),
            "NETO": round(r["NETO"], 1),
            "eFG%": round(ff["eFG%"], 1),
            "PER%": round(ff["PER%"], 1),
            "RO%": round(ff["RO%"], 1),
        }
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).T
    for col in ("PJ", "V", "D"):
        df[col] = df[col].astype(int)
    return df


def away_absences(players: pd.DataFrame, team: str) -> list[dict]:
    """Jugadores habituales que faltan con frecuencia en los partidos fuera de casa."""
    own = players[players["team"] == team]
    if own.empty:
        return []
    total_games = own["match_id"].nunique()
    home_games = own[own["home"]]["match_id"].nunique()
    away_games = own[~own["home"]]["match_id"].nunique()
    if away_games < 2 or home_games < 1:
        return []
    listed_total = own.groupby("player")["match_id"].nunique()
    regulars = listed_total[listed_total >= max(2, total_games / 2)].index
    home_counts = own[own["home"]].groupby("player")["match_id"].nunique()
    away_counts = own[~own["home"]].groupby("player")["match_id"].nunique()
    minutes = own.groupby("player")["MIN"].sum()
    result = []
    for p in regulars:
        h = int(home_counts.get(p, 0))
        a = int(away_counts.get(p, 0))
        # Habitual en casa que falta en al menos la mitad de las salidas.
        if h >= max(1, home_games / 2) and a <= away_games / 2:
            result.append({"player": p, "away_played": a, "away_games": away_games})
    return sorted(result, key=lambda item: -minutes[item["player"]])


def recent_role_changes(players: pd.DataFrame, team: str, last_n: int = 3) -> list[dict]:
    """Jugadores cuyo volumen de minutos o tiros ha cambiado en las últimas jornadas."""
    own = players[players["team"] == team]
    rounds = sorted(own["round"].unique())
    if len(rounds) < last_n + 2:
        return []
    recent_rounds = set(rounds[-last_n:])
    prior_rounds = set(rounds[:-last_n])
    recent = own[own["round"].isin(recent_rounds)].assign(TCA=lambda d: d["T2A"] + d["T3A"])
    prior = own[own["round"].isin(prior_rounds)].assign(TCA=lambda d: d["T2A"] + d["T3A"])
    r_stats = recent.groupby("player")[["MIN", "TCA"]].mean()
    p_stats = prior.groupby("player")[["MIN", "TCA"]].mean()
    changes = []
    for p in r_stats.index.intersection(p_stats.index):
        r_min, p_min = float(r_stats.loc[p, "MIN"]), float(p_stats.loc[p, "MIN"])
        r_fga, p_fga = float(r_stats.loc[p, "TCA"]), float(p_stats.loc[p, "TCA"])
        if max(r_min, p_min) < 8:
            continue
        d_min = r_min - p_min
        d_fga = r_fga - p_fga
        if abs(d_min) >= 5.0 or abs(d_fga) >= 2.5:
            changes.append(
                {
                    "player": p,
                    "min_recent": round(r_min, 1),
                    "min_prior": round(p_min, 1),
                    "fga_recent": round(r_fga, 1),
                    "fga_prior": round(p_fga, 1),
                    "direction": "sube" if (d_min + 2 * d_fga) > 0 else "baja",
                }
            )
    return sorted(changes, key=lambda c: -abs(c["min_recent"] - c["min_prior"]))
