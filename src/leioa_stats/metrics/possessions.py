"""Posesiones reales desde el jugada a jugada: ataque estático, transición y tras tiempo muerto."""

from pathlib import Path

import pandas as pd

from leioa_stats.metrics.lineups import elapsed_seconds
from leioa_stats.parse import iter_matches
from leioa_stats.validate import (
    DEF_REBOUND,
    DUNK,
    FT_MADE,
    FT_MISSED,
    PERIOD_END,
    POINTS,
    THREE_MADE,
    THREE_MISSED,
    TIMEOUT,
    TURNOVER,
    TWO_MADE,
    TWO_MISSED,
)

TRANSITION_SECONDS = 8
MADE_FG = {TWO_MADE, DUNK, THREE_MADE}
MISSED_FG = {TWO_MISSED, THREE_MISSED}


def possession_rows(match: dict, stats: dict, moves: list[dict]) -> list[dict]:
    """Reconstruye las posesiones del partido desde el jugada a jugada."""
    names = {t["teamIdIntern"]: t["name"] for t in stats["teams"]}
    durations = stats["periodDurationList"]
    rows: list[dict] = []
    current_team: int | None = None
    start_sec = 0.0
    pts = 0
    is_transition = False
    after_timeout: set[int] = set()
    is_ato = False

    def close(end_sec: float) -> None:
        nonlocal current_team, pts, is_transition, is_ato
        if current_team is None or current_team not in names:
            current_team = None
            pts = 0
            is_transition = False
            is_ato = False
            return
        rows.append(
            {
                "match_id": match["id"],
                "team": names[current_team],
                "pts": pts,
                "transition": is_transition,
                "ato": is_ato,
                "seconds": max(0.0, end_sec - start_sec),
            }
        )
        current_team = None
        pts = 0
        is_transition = False
        is_ato = False

    last_change_sec: float | None = None
    for i, move in enumerate(moves):
        code = move["idMove"]
        team = move.get("idTeam")
        now = elapsed_seconds(move, durations)

        if code == TIMEOUT and team in names:
            after_timeout.add(team)
            last_change_sec = None
            continue

        if code == PERIOD_END:
            close(now)
            last_change_sec = None
            after_timeout.clear()
            continue

        if team not in names:
            continue

        # Si cambia de equipo sin haber cerrado la anterior, la cerramos aquí.
        if current_team is not None and team != current_team and code != DEF_REBOUND:
            if code in MADE_FG | MISSED_FG | {TURNOVER, FT_MADE, FT_MISSED}:
                close(now)

        if current_team is None:
            current_team = team
            start_sec = now
            is_ato = team in after_timeout
            after_timeout.discard(team)
            is_transition = (
                not is_ato
                and last_change_sec is not None
                and (now - last_change_sec) <= TRANSITION_SECONDS
            )

        if code in POINTS and team == current_team:
            pts += POINTS[code]

        if code in MADE_FG or code == TURNOVER:
            close(now)
            last_change_sec = now
        elif code == DEF_REBOUND:
            # El rebote defensivo cierra la posesión del rival e inicia la transición propia.
            if current_team is not None and current_team != team:
                close(now)
            last_change_sec = now
        elif code in (FT_MADE, FT_MISSED):
            # Si no hay otro tiro libre en el mismo segundo, cierra posesión en acierto.
            next_is_ft = (
                i + 1 < len(moves)
                and moves[i + 1]["idMove"] in (FT_MADE, FT_MISSED)
                and moves[i + 1].get("idTeam") == team
                and elapsed_seconds(moves[i + 1], durations) == now
            )
            if not next_is_ft and code == FT_MADE:
                close(now)
                last_change_sec = now

    return rows


def possession_summary(possessions: pd.DataFrame, team: str) -> pd.DataFrame:
    """Resumen PBP: ataque estático vs. transición y primera posesión tras tiempo muerto (ATO)."""
    own = possessions[possessions["team"] == team]
    if own.empty:
        return pd.DataFrame()
    rows = {}
    for label, sub in (
        ("Total PBP", own),
        ("Estático", own[~own["transition"]]),
        ("Transición (≤8 s)", own[own["transition"]]),
        ("Tras tiempo muerto (ATO)", own[own["ato"]]),
    ):
        n = len(sub)
        if n == 0:
            continue
        rows[label] = {
            "Posesiones": n,
            "% del total": round(100 * n / len(own), 1),
            "PTS/100 pos.": round(100 * sub["pts"].sum() / n, 1) if n >= 5 else float("nan"),
        }
    df = pd.DataFrame(rows).T
    df["Posesiones"] = df["Posesiones"].astype(int)
    return df


def calibrate_ft_factor(raw_dir: Path) -> float:
    """Estima empíricamente el factor de tiros libres comparando posesiones PBP y box score."""
    pbp_total = 0
    box_base = 0.0
    fta_total = 0.0
    for match, stats, moves in iter_matches(raw_dir, skip_missing=True):
        pbp_total += len(possession_rows(match, stats, moves))
        for t in stats["teams"]:
            d = t["data"]
            box_base += (
                d["shotsOfTwoAttempted"]
                + d["shotsOfThreeAttempted"]
                + d["lost"]
                - d["offensiveRebound"]
            )
            fta_total += d["shotsOfOneAttempted"]
    if fta_total == 0:
        return 0.44
    return round((pbp_total - box_base) / fta_total, 3)
