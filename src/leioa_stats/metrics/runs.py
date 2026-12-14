"""Detección de parciales clave en un partido para guiar la revisión de vídeo."""

import pandas as pd

from leioa_stats.metrics.lineups import elapsed_seconds
from leioa_stats.validate import OFF_REBOUND, POINTS, TURNOVER


def _clock_label(move: dict) -> str:
    period = move["period"]
    prefix = f"C{period}" if period <= 4 else f"PR{period - 4}"
    return f"{prefix} · {move['min']:02d}:{move['sec']:02d}"


def _best_segment(
    events: list[dict], target_is_own: bool, min_margin: int
) -> tuple[int, int] | None:
    """Índice (inicio, fin) del mayor parcial neto no solapado para el lado elegido."""
    best_diff = 0
    best_span = None
    for i in range(len(events)):
        if events[i]["used"]:
            continue
        own_pts = 0
        opp_pts = 0
        for j in range(i, len(events)):
            if events[j]["used"]:
                break
            if events[j]["own"]:
                own_pts += events[j]["pts"]
            else:
                opp_pts += events[j]["pts"]
            diff = (own_pts - opp_pts) if target_is_own else (opp_pts - own_pts)
            scored = own_pts if target_is_own else opp_pts
            if diff >= min_margin and scored >= 8 and diff > best_diff:
                best_diff = diff
                best_span = (i, j)
    return best_span


def _dominant_lineup(match_stints: pd.DataFrame, start_s: float, end_s: float) -> list[str]:
    if match_stints.empty:
        return []
    durations: dict[str, float] = {}
    for _, stint in match_stints.iterrows():
        overlap = min(end_s, float(stint["end"])) - max(start_s, float(stint["start"]))
        if overlap > 0:
            lineup = str(stint["lineup"])
            durations[lineup] = durations.get(lineup, 0.0) + overlap
    if not durations:
        return []
    top_lineup = max(durations, key=durations.__getitem__)
    return top_lineup.split(" | ")


def key_runs(
    stats: dict,
    moves: list[dict],
    match_stints: pd.DataFrame,
    team_name: str,
    top: int = 2,
    min_margin: int = 6,
) -> list[dict]:
    """Devuelve los mayores parciales a favor y en contra con contexto para vídeo."""
    names = {t["teamIdIntern"]: t["name"] for t in stats["teams"]}
    durations = stats["periodDurationList"]
    events = []
    for move in moves:
        team = names.get(move.get("idTeam"))
        pts = POINTS.get(move["idMove"])
        if team is None or pts is None:
            continue
        events.append(
            {
                "own": team == team_name,
                "pts": pts,
                "sec": elapsed_seconds(move, durations),
                "label": _clock_label(move),
                "used": False,
            }
        )
    if not events:
        return []

    runs = []
    for target_is_own, side in ((True, "favor"), (False, "contra")):
        for _ in range(top):
            span = _best_segment(events, target_is_own, min_margin)
            if span is None:
                break
            i, j = span
            for k in range(i, j + 1):
                events[k]["used"] = True
            start_s, end_s = events[i]["sec"], events[j]["sec"]
            own_pts = sum(e["pts"] for e in events[i : j + 1] if e["own"])
            opp_pts = sum(e["pts"] for e in events[i : j + 1] if not e["own"])
            own_tov = 0
            opp_tov = 0
            scoring_orb = 0
            for move in moves:
                sec = elapsed_seconds(move, durations)
                if start_s <= sec <= end_s:
                    m_team = names.get(move.get("idTeam"))
                    if move["idMove"] == TURNOVER:
                        if m_team == team_name:
                            own_tov += 1
                        elif m_team is not None:
                            opp_tov += 1
                    elif move["idMove"] == OFF_REBOUND:
                        if (m_team == team_name) == target_is_own:
                            scoring_orb += 1
            runs.append(
                {
                    "side": side,
                    "own_pts": own_pts,
                    "opp_pts": opp_pts,
                    "margin": (own_pts - opp_pts) if target_is_own else (opp_pts - own_pts),
                    "start": events[i]["label"],
                    "end": events[j]["label"],
                    "start_sec": start_s,
                    "own_tov": own_tov,
                    "opp_tov": opp_tov,
                    "scoring_orb": scoring_orb,
                    "lineup": _dominant_lineup(match_stints, start_s, end_s),
                }
            )
    return sorted(runs, key=lambda r: r["start_sec"])
