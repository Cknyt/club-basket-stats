"""Genera la web estática en site/.

Páginas: la temporada del equipo, sus jugadores, sus temporadas pasadas, la comparativa con
cualquier equipo de la liga, una por cada partido suyo y una por cada equipo de la liga
(scouting de rivales).
"""

import hashlib
import json
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import escape
from plotly.offline import get_plotlyjs

from leioa_stats import ai_report
from leioa_stats.download import TEAM_NAME, involves
from leioa_stats.format import display_name, number, short_labels, short_name
from leioa_stats.history import CURRENT_SEASON, past_players, past_seasons, shooting_history
from leioa_stats.metrics.adjusted import adjusted_ratings, forecast, recent_form
from leioa_stats.metrics.advanced import (
    four_factors,
    games_summary,
    player_usage,
    ratings,
    team_advanced,
    team_games,
)
from leioa_stats.metrics.assists import assisted_shares, basket_rows, connections
from leioa_stats.metrics.basic import add_shooting, player_season, team_season
from leioa_stats.metrics.clutch import (
    clutch_record,
    clutch_rows,
    clutch_summary,
    timeout_rows,
    timeout_summary,
)
from leioa_stats.metrics.confidence import league_spread
from leioa_stats.metrics.fouls import bonus_minutes, foul_rows, foul_trouble
from leioa_stats.metrics.insights import (
    PLAYER_MIN_MINUTES,
    match_insights,
    shooting_baseline,
    team_insights,
)
from leioa_stats.metrics.league import (
    COMPARISON,
    EXTRA_COLUMNS,
    league_average,
    league_table,
    player_profiles,
    profile_average,
    profile_ranks,
    ranks,
    team_profiles,
)
from leioa_stats.metrics.lineups import (
    best_first,
    combination_summary,
    garbage_minutes,
    lineup_summary,
    player_on_off,
    player_on_off_factors,
    stint_rows,
)
from leioa_stats.metrics.origins import origin_rows, origin_summary
from leioa_stats.metrics.possessions import possession_rows, possession_summary
from leioa_stats.metrics.preview import (
    actual_values,
    describe,
    fulfilled,
    key_matchups,
    team_matchups,
)
from leioa_stats.metrics.quarters import QUARTER_COLUMNS, quarter_summary
from leioa_stats.metrics.rotation import (
    availability,
    closers,
    minute_shares,
    missed_last_game,
    starters,
)
from leioa_stats.metrics.runs import key_runs
from leioa_stats.metrics.scouting import league_player_explorer
from leioa_stats.metrics.seasons import TEAM_METRICS, returning_players, team_seasons
from leioa_stats.metrics.shots import add_zones, shot_quality_summary, side_asymmetry, zone_summary
from leioa_stats.metrics.similarity import most_similar, player_features
from leioa_stats.metrics.splits import away_absences, home_away_split, recent_role_changes
from leioa_stats.metrics.turnovers import live_share, turnover_profiles, turnover_rows
from leioa_stats.parse import RAW_DIR, build_tables, iter_matches
from leioa_stats.staff import describe_player, load_staff, unavailable
from leioa_stats.validate import POINTS, validate_match
from leioa_stats.web import charts
from leioa_stats.web.glossary import ENTRIES, TERMS

SITE_DIR = Path("site")
HERE = Path(__file__).parent
TOP_LINEUPS = 10

TEAM_COLUMNS = ["PTS/PJ", "TC%", "T2%", "T3%", "T1%", "eFG%", "TS%", "RT/PJ", "RO/PJ",
                "RD/PJ", "AS/PJ", "PER/PJ", "REC/PJ", "TAP/PJ", "FP/PJ"]  # fmt: skip
PLAYER_COLUMNS = ["PJ", "TIT", "MIN/PJ", "PTS/PJ", "RT/PJ", "AS/PJ", "PER/PJ", "TC%", "T3M",
                  "T3A", "T3%", "T1%", "eFG%", "TS%", "USO%", "PTS/40"]  # fmt: skip
BOX_COLUMNS = ["Dorsal", "MIN", "PTS", "TC", "T3", "T1", "RO", "RD", "RT", "AS", "PER", "REC",
               "TAP", "FP", "FR", "VAL", "+/-"]  # fmt: skip
LINEUP_COLUMNS = ["MIN", "PTS", "PTS_opp", "+/-", "POSS", "ORtg", "DRtg", "NETO"]
SCOUTING_COLUMNS = ["PJ", "MIN/PJ", "PTS/PJ", "USO%", "TS%", "eFG%", "T3A", "T3%", "T1%", "RT/PJ",
                    "AS/PJ", "PER/PJ", "% asistidas", "% cerca del aro", "% triples",
                    "Perfil"]  # fmt: skip
LEAGUE_COLUMNS = ["PJ", "V", "D", "RITMO", "ORtg", "DRtg", "NETO", "eFG%", "PER%", "RO%", "TL/TC"]
# Columnas añadidas a la clasificación de la portada: neto ajustado y forma reciente.
LEAGUE_EXTRA_COLUMNS = ["NETO aj.", "Forma"]
COMBO_COLUMNS = ["MIN", "+/-", "POSS", "ORtg", "DRtg", "NETO"]
TOP_COMBOS = 10
FACTOR_ROWS = ["Ritmo", "Eficiencia (pts/100 pos.)", "eFG%", "PER%", "RO%", "TL/TC"]
# Cifras destacadas de la portada: (columna de la liga, término del glosario, explicación).
KPIS = [
    ("RITMO", "Ritmo", "posesiones por 40 minutos"),
    ("ORtg", "Ataque", "puntos por 100 posesiones"),
    ("DRtg", "Defensa", "puntos encajados por 100 posesiones"),
    ("NETO", "Neto", "diferencia por 100 posesiones"),
]
# Jugadores con mapa de tiros propio en la página de cada equipo (los que más tiran).
TOP_SHOOTERS = 6
# Página de jugadores: todos los que han jugado tienen tarjeta, pero por debajo de estos minutos
# por partido sus cifras dicen poco y la tarjeta se marca en gris, sin el on/off.
FEW_MINUTES_PER_GAME = 10
# Escala de las barras de las tarjetas (el valor que llena la barra entera).
TS_SCALE, USAGE_SCALE = 80, 40
AVERAGE_USAGE = 20  # por definición: 5 jugadores se reparten el 100 % de las jugadas


# El hosting (Apache) guarda en el navegador el CSS y los scripts 30 días y las páginas 1 hora.
# Las páginas pasan a "no-cache": el navegador pregunta en cada visita si han cambiado (si no,
# el servidor responde 304, sin volver a mandarlas). El CSS y los scripts siguen 30 días: como
# su dirección lleva la huella, una versión nueva tiene otra dirección.
HTACCESS = """# Generado por src/leioa_stats/web/build.py: no editar a mano.
<IfModule mod_headers.c>
  <FilesMatch "\\.html$">
    Header set Cache-Control "no-cache"
    Header unset Expires
  </FilesMatch>
</IfModule>
"""


def asset_version(path: Path) -> str:
    """Huella corta del contenido de un archivo (10 caracteres de su SHA-256)."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def slug(name: str) -> str:
    """'ELABORADOS NATURALES VALLE DE EGÜÉS' -> 'elaborados-naturales-valle-de-egues'."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return "-".join("".join(c if c.isalnum() else " " for c in ascii_name.lower()).split())


def table(df: pd.DataFrame, index_name: str = "") -> str:
    """Tabla HTML. Las celdas sin dato (por ejemplo, un % sin intentos) se muestran con '–'."""
    df = df.copy()
    # El nombre del índice va en la esquina de la cabecera, no en una segunda fila.
    df.index.name = None
    df.columns.name = index_name or None
    return df.to_html(classes="data", border=0, na_rep="–", float_format=number)


def _surname(player: str) -> str:
    """Primer apellido (o nombre si solo hay una palabra) para etiquetas compactas."""
    parts = display_name(player).split()
    return parts[1] if len(parts) > 1 else parts[0]


def format_insight(text: str) -> str:
    """Separa en negrita la consigna táctica del respaldo numérico."""
    escaped = str(escape(text))
    if ": " in escaped:
        head, tail = escaped.split(": ", 1)
        return f'<strong>{head}:</strong> <span class="insight-detail">{tail}</span>'
    if ". " in escaped:
        head, tail = escaped.split(". ", 1)
        return f'<strong>{head}.</strong> <span class="insight-detail">{tail}</span>'
    return escaped


def lineup_table(
    lineups: pd.DataFrame,
    numbers: dict[str, str],
    with_names: bool = False,
    top: int = TOP_LINEUPS,
) -> str:
    # Se eligen los más usados (más muestra) y esos se ordenan de mejor a peor.
    lineups = best_first(lineups.head(top))
    if with_names:
        lineups.index = [
            " · ".join(
                f"{numbers.get(p, '?')} {_surname(p)}"
                for p in sorted(lineup.split(" | "), key=lambda x: _dorsal_key(numbers.get(x, "?")))
            )
            for lineup in lineups.index
        ]
    else:
        lineups.index = [
            "-".join(sorted((numbers.get(p, "?") for p in lineup.split(" | ")), key=_dorsal_key))
            for lineup in lineups.index
        ]
    return table(lineups[LINEUP_COLUMNS].rename(columns={"PTS_opp": "PTS rival"}), "Quinteto")


def _dorsal_key(number_: str) -> int:
    return int(number_) if number_.isdigit() else 999


def legend(numbers: dict[str, str]) -> list[tuple[str, str]]:
    return sorted(
        ((n, display_name(p)) for p, n in numbers.items()), key=lambda x: _dorsal_key(x[0])
    )


def match_date(match: dict, with_time: bool = True) -> str:
    """'2026-10-10 19:15:00' -> '10/10/2026 19:15'."""
    moment = datetime.fromisoformat(match["datetime"])
    return moment.strftime("%d/%m/%Y %H:%M" if with_time else "%d/%m/%Y")


def match_title(match: dict) -> str:
    return (
        f"{display_name(match['local'])} {match['local_score']}-{match['visitor_score']} "
        f"{display_name(match['visitor'])}"
    )


def box_score(players: pd.DataFrame, on_off: pd.DataFrame | None = None) -> pd.DataFrame:
    """Box score de un equipo en un partido. Con on_off añade el +/- reconstruido."""
    df = add_shooting(players.set_index("player"))
    on_court = on_off.index if on_off is not None else []
    df = df[(df["MIN"] > 0) | df.index.isin(on_court)]
    df["Dorsal"] = df["number"]
    df["TC"] = df["TCM"].astype(str) + "/" + df["TCA"].astype(str)
    df["T3"] = df["T3M"].astype(str) + "/" + df["T3A"].astype(str)
    df["T1"] = df["T1M"].astype(str) + "/" + df["T1A"].astype(str)
    columns = BOX_COLUMNS
    if on_off is not None:
        df["+/-"] = on_off["+/-"].reindex(df.index).fillna(0).astype(int)
    else:
        columns = [c for c in BOX_COLUMNS if c != "+/-"]
    df = df.sort_values("MIN", ascending=False)[columns]
    df.index = short_labels(df.index)
    return df


def insights_for(team_name, tables, league, average, season):
    """Conclusiones de un equipo con las referencias de toda la liga."""
    shots = tables["shots"]
    profiles = turnover_profiles(tables["turnovers"])
    share = profiles["% con robo"].get(team_name)
    turnovers = None if share is None or pd.isna(share) else (share, tables["live_share"])
    return team_insights(
        team_name,
        league,
        average,
        season,
        shots[shots["team"] == team_name],
        shots,
        spread=tables["spread"],
        shooting=tables["shooting"],
        turnovers=turnovers,
    )


def quarters_and_origins(tables, team_name) -> dict:
    """Tablas por cuartos y de origen de los puntos de un equipo (temporada y scouting)."""
    origins = tables["origins"]
    summary = pd.DataFrame(
        {
            display_name(team_name): origin_summary(origins[origins["team"] == team_name]),
            "Rivales": origin_summary(origins[origins["opponent"] == team_name]),
            "Media de la liga": origin_summary(origins),
        }
    ).T
    quarters = quarter_summary(tables["quarters"], tables["shots"], team_name)
    return {"quarters": table(quarters[QUARTER_COLUMNS], "Cuarto"), "origins": table(summary)}


CHECK = {True: "Sí", False: "No", None: "–"}
SIDE_LABELS = {"ataque": "Nuestro ataque", "defensa": "Su ataque"}
VERDICT_LABELS = {"ventaja": "A favor", "desventaja": "En contra", "choque": "Choque", "": "–"}


def match_review(match, tables, team_name, rival, own_game, shots) -> dict | None:
    """Lo que decía la previa (solo con las jornadas anteriores) frente a lo que pasó."""
    items = team_matchups(
        tables["teams"], tables["shots"], team_name, rival, before_round=match["round"]
    )
    if not items:
        return None
    actual = actual_values(
        own_game, shots[shots["team"] == team_name], shots[shots["team"] != team_name]
    )
    rows = []
    for m in items:
        real = actual[(m.key, m.side)]
        rows.append(
            {
                "Cifra": m.label.split(" (")[0].capitalize(),
                "Lado": SIDE_LABELS[m.side],
                "Previa": VERDICT_LABELS[m.verdict],
                "Esperable": round(m.expected, 1),
                "Real": round(real, 1) if pd.notna(real) else None,
                "¿Se cumplió?": CHECK[fulfilled(m, real)],
            }
        )
    with_verdict = [fulfilled(m, actual[(m.key, m.side)]) for m in items]
    checked = [v for v in with_verdict if v is not None]
    return {
        "table": table(pd.DataFrame(rows).set_index("Cifra"), "Cifra"),
        "hits": sum(checked),
        "checked": len(checked),
        "rounds": match["round"] - 1,
    }


def match_page(match, stats, moves, tables, stints, team_name) -> dict:
    """Datos de la página de un partido."""
    match_id = match["id"]
    teams = tables["teams"][tables["teams"]["match_id"] == match_id]
    players = tables["players"][tables["players"]["match_id"] == match_id]
    shots = tables["shots"][tables["shots"]["match_id"] == match_id]
    match_stints = stints[stints["match_id"] == match_id]
    games = team_games(teams)
    own_game = games[games["team"] == team_name]
    rival = own_game["opponent"].iloc[0]

    advanced = pd.DataFrame(
        {
            display_name(team_name): four_factors(own_game),
            display_name(rival): four_factors(own_game, "_opp"),
        }
    )
    rating = ratings(own_game)
    efficiency = pd.DataFrame(
        {
            display_name(team_name): [rating["ORtg"]],
            display_name(rival): [rating["DRtg"]],
        },
        index=["Eficiencia (pts/100 pos.)"],
    )
    quarters = pd.DataFrame(
        {
            display_name(t["name"]): [p["score"] for p in t["periods"]] + [t["data"]["score"]]
            for t in stats["teams"]
        },
        index=[
            *(f"C{i + 1}" if i < 4 else f"PR{i - 3}" for i in range(len(stats["periods"]))),
            "Total",
        ],
    ).T
    numbers = players[players["team"] == team_name].set_index("player")["number"].to_dict()
    issues = validate_match(stats, moves)
    home = next(t["name"] for t in stats["teams"] if t["teamIdIntern"] == stats["localId"])
    sign = 1 if home == team_name else -1
    score_diffs = [
        sign * (int(local) - int(visitor))
        for local, visitor in (m["score"].split("-") for m in moves if m["idMove"] in POINTS)
    ]
    runs = [
        {
            **r,
            "lineup_text": " · ".join(
                f"{numbers.get(p, '?')} {_surname(p)}"
                for p in sorted(r["lineup"], key=lambda x: _dorsal_key(numbers.get(x, "?")))
            ),
        }
        for r in key_runs(stats, moves, match_stints, team_name)
    ]
    return {
        "review": match_review(match, tables, team_name, rival, own_game, shots),
        "keys": match_insights(own_game, score_diffs, team_name, rival),
        "runs": runs,
        "match": match,
        "title": match_title(match),
        "date": match_date(match),
        "rival": display_name(rival),
        "possessions": number(round(rating["POSS"], 1)),
        "pace": number(round(rating["RITMO"], 1)),
        "quarters": table(quarters),
        "factors": table(pd.concat([efficiency, advanced]).round(1)),
        "box": table(box_score(players[players["team"] == team_name], player_on_off(match_stints))),
        "box_rival": table(box_score(players[players["team"] != team_name])),
        "timeline": charts.to_html(charts.score_timeline(stats, moves, team_name, runs=runs)),
        "shots": charts.to_html(charts.shot_chart(shots[shots["team"] == team_name])),
        "shots_rival": charts.to_html(charts.shot_chart(shots[shots["team"] != team_name])),
        "zones": table(zone_summary(shots[shots["team"] == team_name]), "Zona"),
        "lineups": lineup_table(lineup_summary(match_stints), numbers),
        "legend": legend(numbers),
        "issues": [i for i in issues if i.severity != "info"],
        "leaders": table(
            box_score(players[players["team"] == team_name])
            .sort_values("PTS", ascending=False)
            .head(3)[["PTS", "RT", "AS", "VAL"]],
            "Jugador",
        ),
    }


def combo_table(stints, size: int) -> str:
    combos = best_first(combination_summary(stints, size).head(TOP_COMBOS))
    combos.index = [" · ".join(short_name(p) for p in combo.split(" | ")) for combo in combos.index]
    title = "Pareja" if size == 2 else "Trío"
    return table(combos[COMBO_COLUMNS], title)


def season_page(matches, tables, stints, team_name, upcoming) -> dict:
    """Datos de la página de temporada. `matches` son solo los partidos del equipo."""
    players = tables["players"]
    shots = tables["shots"]
    own_players = players[players["team"] == team_name]
    numbers = own_players.groupby("player")["number"].last().to_dict()

    league = league_table(tables["teams"])
    next_match = upcoming[0] if upcoming else None
    next_rival = next_rival_of(upcoming, team_name)
    form = recent_form(tables["teams"], tables["spread"]["NETO"])
    shown = league.join(adjusted_ratings(tables["teams"])).join(form["Forma"])
    league_rows = [
        {
            "name": display_name(name),
            "slug": slug(name),
            "own": name == team_name,
            "next": name == next_rival,
            "values": [
                row[c] if isinstance(row[c], str) else number(row[c])
                for c in LEAGUE_COLUMNS + LEAGUE_EXTRA_COLUMNS
            ],
        }
        for name, row in shown.iterrows()
    ]

    team = team_season(tables["teams"], team_name)
    team.index = [display_name(i) for i in team.index]
    full_season = (
        player_season(players, team_name)
        .join(player_usage(players, tables["teams"], team_name))
        .join(player_profiles(players, shots, team_name).drop(columns="TCA"))
    )
    insights = insights_for(team_name, tables, league, league_average(tables["teams"]), full_season)
    on_off = player_on_off(stints)
    on_off.index = short_labels(on_off.index)
    on_off_factors = player_on_off_factors(stints)
    if not on_off_factors.empty:
        on_off_factors.index = short_labels(on_off_factors.index)
    pbp_poss = possession_summary(tables["possessions"], team_name)
    shot_quality = shot_quality_summary(shots[shots["team"] == team_name], shots).to_frame().T
    shot_quality.index = [display_name(team_name)]
    sides = side_asymmetry(shots[shots["team"] == team_name])
    advanced = team_advanced(tables["teams"], team_name)
    advanced.columns = [display_name(c) for c in advanced.columns]

    per_game = games_summary(tables["teams"], team_name)
    games = []
    for match, stats, moves in matches:
        row = per_game.loc[
            (match["round"], match["visitor"] if match["local"] == team_name else match["local"])
        ]
        won = (match["local_score"] > match["visitor_score"]) == (match["local"] == team_name)
        issues = [i for i in validate_match(stats, moves) if i.severity != "info"]
        games.append(
            {
                "match": match,
                "title": match_title(match),
                "home": display_name(match["local"]),
                "away": display_name(match["visitor"]),
                "own_home": match["local"] == team_name,
                "won": won,
                "date": match_date(match, with_time=False),
                "pace": number(row["RITMO"]),
                "ortg": number(row["ORtg"]),
                "drtg": number(row["DRtg"]),
                "net": number(row["NETO"]),
                "issues": len(issues),
            }
        )
    incomplete = stints.loc[stints["size"] != 5, "seconds"].sum() / 60
    own_ids = {match["id"] for match, _, _ in matches}
    rival_shots = shots[shots["match_id"].isin(own_ids) & (shots["team"] != team_name)]
    zones = zone_summary(shots[shots["team"] == team_name])
    team_ranks = ranks(league, team_name)
    kpis = [
        {
            "term": term,
            "value": ("+" if column == "NETO" and league.loc[team_name, column] > 0 else "")
            + number(league.loc[team_name, column]),
            "detail": detail,
            "rank": team_ranks[column],
        }
        for column, term, detail in KPIS
    ]
    clutch = clutch_summary(tables["clutch"], team_name)
    if not clutch.empty:
        clutch.index = short_labels(clutch.index)
    clutch_wins, clutch_losses = clutch_record(tables["clutch_games"], team_name)
    links = connections(tables["baskets"], team_name, top=5)
    if not links.empty:
        links = links.assign(Pasa=short_labels(links["Pasa"]), Anota=short_labels(links["Anota"]))
    return {
        **quarters_and_origins(tables, team_name),
        "kpis": kpis,
        "n_teams": len(league),
        "zone_bars": [
            {
                "zone": zone,
                "attempts": int(row["TCA"]),
                "pct": number(row["%"]) if row["TCA"] else "–",
                "share": number(row["% de los tiros"]),
                # Ancho de la barra en CSS: con punto decimal, no con coma.
                "width": f"{row['% de los tiros']:.1f}",
            }
            for zone, row in zones.iterrows()
        ],
        "insights": insights,
        "games": games,
        "wins": sum(g["won"] for g in games),
        "losses": sum(not g["won"] for g in games),
        "team": table(team[TEAM_COLUMNS]),
        "advanced": table(advanced),
        "on_off": table(on_off, "Jugador"),
        "lineups": lineup_table(lineup_summary(stints), numbers),
        "lineups_incomplete": number(round(incomplete, 1)) if incomplete else None,
        "legend": legend(numbers),
        "shots": charts.to_html(charts.shot_chart(shots[shots["team"] == team_name])),
        "zone_court": charts.zone_court_svg(shots[shots["team"] == team_name], shots),
        "zones": table(zones, "Zona"),
        "zones_rivals": table(zone_summary(rival_shots), "Zona"),
        "issues_total": sum(g["issues"] for g in games),
        "next_match": next_match,
        "next_date": match_date(next_match) if next_match else None,
        "next_home": next_match is not None and next_match["local"] == team_name,
        "next_rival": display_name(next_rival) if next_rival else None,
        "next_rival_slug": slug(next_rival) if next_rival else None,
        "league_columns": LEAGUE_COLUMNS + LEAGUE_EXTRA_COLUMNS,
        "pairs": combo_table(stints, 2),
        "trios": combo_table(stints, 3),
        "garbage": number(round(garbage_minutes(stints), 1)),
        "league_rows": league_rows,
        "clutch": table(clutch, "Jugador") if not clutch.empty else "",
        "clutch_record": f"{clutch_wins}-{clutch_losses}",
        "clutch_games": clutch_wins + clutch_losses,
        "connections": table(links.set_index("Pasa"), "Pasa") if not links.empty else "",
        "on_off_factors": table(on_off_factors, "Jugador") if not on_off_factors.empty else "",
        "pbp_possessions": table(pbp_poss, "Situación") if not pbp_poss.empty else "",
        "shot_quality": table(shot_quality, "Equipo") if not shots.empty else "",
        "side_split": table(sides, "Lado") if not sides.empty else "",
    }


def _bar(value: float, scale: float) -> str:
    """Ancho de una barra en % (con punto decimal, para CSS)."""
    return f"{min(100, 100 * value / scale):.1f}" if pd.notna(value) else "0"


def _signed(value: float) -> str:
    return ("+" if value > 0 else "") + number(value)


def players_page(tables, stints, team_name, past: dict | None = None) -> dict:
    """Datos de la página de jugadores del equipo: una tarjeta por jugador y la tabla completa."""
    players = tables["players"]
    season = player_season(players, team_name).join(
        player_usage(players, tables["teams"], team_name)
    )
    on_off = player_on_off(stints)
    team_ts = team_season(tables["teams"], team_name).loc[team_name, "TS%"]
    trouble = foul_trouble(tables["fouls"], players, team_name, 0)
    own_players = players[players["team"] == team_name]
    uuids = own_players.groupby("player")["player_id"].last().to_dict()
    has_second_half = (own_players["round"] > 13).any()
    past_by_uuid: dict[str, tuple[str, pd.Series]] = {}
    if past:
        for season_name in sorted(past.keys(), reverse=True):
            p_df = past[season_name]["players"]
            if p_df.empty or "player_id" not in p_df.columns:
                continue
            p_stats = p_df.groupby("player_id")[["MIN", "PTS"]].sum()
            p_games = p_df[p_df["MIN"] > 0].groupby("player_id").size()
            for uid, p_row in p_stats.iterrows():
                if uid and uid not in past_by_uuid and uid in p_games.index:
                    past_by_uuid[uid] = (
                        season_name,
                        pd.Series(
                            {
                                "MIN/PJ": p_row["MIN"] / p_games[uid],
                                "PTS/PJ": p_row["PTS"] / p_games[uid],
                            }
                        ),
                    )
    cards, not_played = [], []
    for player, row in season.sort_values("MIN/PJ", ascending=False).iterrows():
        # Convocado sin llegar a jugar: no hay cifras que enseñar.
        if row["PJ"] == 0:
            not_played.append(display_name(player))
            continue
        # Mismo doble criterio que las conclusiones: pocos minutos por partido o en total
        # (quien ha jugado un solo partido largo tampoco tiene muestra).
        few = row["MIN/PJ"] < FEW_MINUTES_PER_GAME or row["MIN"] < PLAYER_MIN_MINUTES
        # Con pocos minutos, el on/off es puro ruido: no se muestra.
        diff = None if few else on_off["DIFERENCIA"].get(player)
        evolution: list[str] = [f"Pérdidas: {number(round(row['PER'] / row['PJ'], 1))} por partido"]
        if not few:
            if player in trouble.index and trouble.loc[player, "2 en la 1.ª parte"] >= 2:
                evolution.append(
                    f"2+ faltas en 1.ª parte en {int(trouble.loc[player, '2 en la 1.ª parte'])} "
                    f"de {int(row['PJ'])} partidos"
                )
            if has_second_half:
                p_games_df = own_players[own_players["player"] == player]
                first = add_shooting(
                    p_games_df[p_games_df["round"] <= 13][
                        ["T2M", "T2A", "T3M", "T3A", "T1M", "T1A", "PTS"]
                    ]
                    .sum()
                    .to_frame()
                    .T
                )
                second = add_shooting(
                    p_games_df[p_games_df["round"] > 13][
                        ["T2M", "T2A", "T3M", "T3A", "T1M", "T1A", "PTS"]
                    ]
                    .sum()
                    .to_frame()
                    .T
                )
                e1, e2 = first["eFG%"].iloc[0], second["eFG%"].iloc[0]
                if pd.notna(e1) and pd.notna(e2):
                    evolution.append(
                        f"Acierto (eFG%): 1.ª vuelta {number(e1)} % → 2.ª {number(e2)} %"
                    )
            uid = uuids.get(player)
            if uid and uid in past_by_uuid:
                prev_season, prev = past_by_uuid[uid]
                evolution.append(
                    f"{prev_season}: {number(round(prev['MIN/PJ'], 1))} min · "
                    f"{number(round(prev['PTS/PJ'], 1))} pts/pj"
                )
        cards.append(
            {
                "name": display_name(player),
                "few": few,
                "total_min": int(row["MIN"]),
                "games": int(row["PJ"]),
                "sort": {
                    "min": row["MIN/PJ"],
                    "pts": row["PTS/PJ"],
                    "ts": row["TS%"] if pd.notna(row["TS%"]) else 0,
                    "uso": row["USO%"],
                },
                "min": number(row["MIN/PJ"]),
                "pts": number(row["PTS/PJ"]),
                "reb": number(row["RT/PJ"]),
                "ast": number(row["AS/PJ"]),
                "threes": f"{int(row['T3M'])}/{int(row['T3A'])}",
                "ts": number(row["TS%"]) if pd.notna(row["TS%"]) else "–",
                "ts_width": _bar(row["TS%"], TS_SCALE),
                "ts_good": pd.notna(row["TS%"]) and row["TS%"] >= team_ts,
                "uso": number(row["USO%"]),
                "uso_width": _bar(row["USO%"], USAGE_SCALE),
                "diff": _signed(diff) if diff is not None and pd.notna(diff) else None,
                "evolution": evolution,
            }
        )
    full = season[PLAYER_COLUMNS]
    full.index = short_labels(full.index)
    return {
        "cards": cards,
        "not_played": not_played,
        "min_minutes": FEW_MINUTES_PER_GAME,
        "min_total": PLAYER_MIN_MINUTES,
        "team_ts": number(team_ts),
        "ts_mark": _bar(team_ts, TS_SCALE),
        "average_usage": AVERAGE_USAGE,
        "uso_mark": _bar(AVERAGE_USAGE, USAGE_SCALE),
        "players": table(full, "Jugador"),
    }


def next_rival_of(upcoming: list[dict], team_name: str) -> str | None:
    if not upcoming:
        return None
    match = upcoming[0]
    return match["visitor"] if match["local"] == team_name else match["local"]


def better(own: float, other: float, direction: int) -> str | None:
    """Quién sale mejor en una cifra: 'own', 'other' o nadie (empate o cifra sin mejor)."""
    if direction == 0 or pd.isna(own) or pd.isna(other) or own == other:
        return None
    return "own" if (own - other) * direction > 0 else "other"


def comparison_page(tables, team_name, upcoming) -> dict:
    """Datos de la comparativa: el equipo frente a otro de la liga, cifra a cifra."""
    profiles = team_profiles(
        tables["teams"],
        tables["origins"],
        tables["quarters"],
        tables["baskets"],
        tables["turnovers"],
    )
    team_ranks = profile_ranks(profiles)
    average = profile_average(
        tables["teams"], tables["origins"], tables["baskets"], tables["turnovers"]
    )
    league = league_table(tables["teams"])
    teams = {
        slug(name): {
            "name": display_name(name),
            "record": f"{int(league.loc[name, 'V'])}-{int(league.loc[name, 'D'])}",
            "games": int(league.loc[name, "PJ"]),
            "values": [number(v) if pd.notna(v) else "–" for v in row],
            # Para comparar en el navegador: los números sin formato (null si no hay dato).
            "raw": [float(v) if pd.notna(v) else None for v in row],
            "ranks": [int(r) for r in team_ranks.loc[name]],
        }
        for name, row in profiles.iterrows()
    }
    own = teams[slug(team_name)]
    rivals = [(key, data["name"]) for key, data in teams.items() if data is not own]
    rivals.sort(key=lambda item: item[1])
    next_rival = next_rival_of(upcoming, team_name)
    default = slug(next_rival) if next_rival and slug(next_rival) in teams else rivals[0][0]
    rival = teams[default]
    groups, i = [], 0
    for title, rows in COMPARISON:
        items = []
        for column, direction in rows:
            items.append(
                {
                    "column": column,
                    "direction": direction,
                    "extra": column in EXTRA_COLUMNS,
                    "own": own["values"][i],
                    "own_rank": own["ranks"][i],
                    "rival": rival["values"][i],
                    "rival_rank": rival["ranks"][i],
                    "average": number(average[column]),
                    "better": better(own["raw"][i], rival["raw"][i], direction),
                }
            )
            i += 1
        groups.append({"title": title, "rows": items})
    return {
        "own": own,
        "rival": rival,
        "rival_slug": default,
        "next_rival_slug": slug(next_rival) if next_rival else None,
        "rivals": rivals,
        "groups": groups,
        "n_teams": len(teams),
        "teams_json": json.dumps(teams, ensure_ascii=False).replace("</", "<\\/"),
    }


TURNOVER_COLUMNS = ["Con robo", "Falta en ataque", "Otras", "% con robo"]


def _percent_list(values: pd.Series) -> str:
    return ", ".join(f"{display_name(p)} ({number(round(100 * v))} %)" for p, v in values.items())


def rotation_section(team_name, tables, stints) -> dict:
    """Disponibilidad, mapa de minutos, titulares y quién cierra los partidos."""
    players = tables["players"]
    shares = minute_shares(stints)
    numbers = players[players["team"] == team_name].groupby("player")["number"].last().to_dict()
    # Etiquetas cortas para que el mapa quepa en el móvil: dorsal, inicial y primer apellido.
    names = [f"{numbers.get(p, '')} · {short_name(p)}" for p in shares.index]
    available = availability(players, team_name)
    available.index = short_labels(available.index)
    starts = starters(players, team_name)
    return {
        "availability": table(available, "Jugador"),
        "minute_map": charts.to_html(charts.minute_heatmap(shares, names)) if names else "",
        "closers": _percent_list(closers(shares)),
        "starters": ", ".join(f"{display_name(p)} ({n})" for p, n in starts.head(7).items()),
        "missed_last": [display_name(p) for p in missed_last_game(players, team_name)],
    }


def ball_section(team_name, tables) -> dict:
    """Pérdidas por tipo, faltas, conexiones de pase y zonas que concede la defensa."""
    profiles = turnover_profiles(tables["turnovers"])
    games = tables["turnovers"][tables["turnovers"]["team"] == team_name]["match_id"].nunique()
    row = profiles.loc[team_name]
    own = [row[c] / games if c != "% con robo" else row[c] for c in TURNOVER_COLUMNS]
    forced = [
        row[f"{c} forzadas"] / games if c != "% con robo" else row["% con robo forzadas"]
        for c in TURNOVER_COLUMNS
    ]
    turnovers = pd.DataFrame(
        {"Propias": own, "Forzadas al rival": forced}, index=TURNOVER_COLUMNS
    ).T.round(1)
    links = connections(tables["baskets"], team_name)
    for column in ("Pasa", "Anota"):
        links[column] = links[column].map(short_name)
    conceded = tables["shots"][tables["shots"]["opponent"] == team_name]
    trouble = foul_trouble(tables["fouls"], tables["players"], team_name, PLAYER_MIN_MINUTES)
    trouble.index = short_labels(trouble.index)
    clutch = clutch_summary(tables["clutch"], team_name)
    clutch.index = short_labels(clutch.index)
    wins, losses = clutch_record(tables["clutch_games"], team_name)
    return {
        "clutch": table(clutch, "Jugador") if not clutch.empty else "",
        "clutch_record": f"{wins}-{losses}",
        "clutch_games": wins + losses,
        "timeouts": table(timeout_summary(tables["timeouts"], tables["teams"], team_name)),
        "turnovers": table(turnovers),
        "connections": table(links.set_index("Pasa"), "Pasa") if not links.empty else "",
        "fouls": table(trouble, "Jugador"),
        "bonus": table(bonus_minutes(tables["bonus"], team_name)),
        "zones_conceded": table(zone_summary(conceded), "Zona"),
    }


KEY_PLAYERS = 8


def _matchup_item(m, own_name, rival_name) -> dict:
    return {"text": describe(m, own_name, rival_name), "confidence": m.confidence}


def _format_away_absences(players: pd.DataFrame, team: str) -> list[str]:
    return [
        f"{display_name(item['player'])} ({item['away_played']}/{item['away_games']} fuera)"
        for item in away_absences(players, team)
    ]


def _format_role_changes(players: pd.DataFrame, team: str) -> list[str]:
    return [
        f"{display_name(c['player'])} ({c['direction']} de {number(c['min_prior'])} a "
        f"{number(c['min_recent'])} min, {number(c['fga_prior'])}→{number(c['fga_recent'])} tiros)"
        for c in recent_role_changes(players, team)
    ]


def _plain_rule(text: str) -> str:
    """Simplifica una frase táctica para la hoja de vestuario (sin siglas estadísticas)."""
    head = text.split(": ", 1)[0]
    for tag in (" (eFG%)", " (PER%)", " (RO%)", " (TL/TC)", " (ORtg)", " (DRtg)"):
        head = head.replace(tag, "")
    return head


def _locker_cue(player: str, row: pd.Series, foul_prone: set[str]) -> str:
    """Consigna de una línea en lenguaje de vestuario para defender a un rival."""
    t3m, t3a = int(row["T3M"]), int(row["T3A"])
    perfil = str(row["Perfil"]).lower()
    if player in foul_prone:
        return "se carga de faltas pronto: atacarle"
    if t3a >= 8 and t3m / t3a >= 0.33:
        return f"tirador de triple ({t3m}/{t3a}): puntear siempre"
    if t3a >= 8 and t3m / t3a <= 0.20:
        return f"poco acierto de fuera ({t3m}/{t3a}): se puede flotar"
    if perfil == "interior":
        return "juego interior y rebote: cerrar su espalda"
    if float(row["USO%"]) >= 22:
        return "referencia ofensiva principal: negar recepción"
    return f"perfil {perfil}, {number(row['PTS/PJ'])} pts/pj"


def preview_page(rival, tables, stints, league, average, team_name, upcoming, staff) -> dict:
    """Informe prepartido contra un rival: claves, a quién parar, rotación e ideas."""
    own_name, rival_name = display_name(team_name), display_name(rival)
    items = team_matchups(tables["teams"], tables["shots"], team_name, rival)
    players = tables["players"]
    season = (
        player_season(players, rival)
        .join(player_usage(players, tables["teams"], rival))
        .join(player_profiles(players, tables["shots"], rival).drop(columns="TCA"))
    )
    insights = insights_for(rival, tables, league, average, season)
    trouble = foul_trouble(tables["fouls"], players, rival, PLAYER_MIN_MINUTES)
    fouls = [
        f"{display_name(p)} se carga de faltas pronto: llegó a 2 faltas antes del descanso en "
        f"{int(row['2 en la 1.ª parte'])} de sus {int(row['PJ'])} partidos. Atacarle."
        for p, row in trouble.iterrows()
        if row["2 en la 1.ª parte"] >= 2 and row["2 en la 1.ª parte"] >= row["PJ"] / 2
    ]
    rival_players = players[players["team"] == rival]
    last_round = rival_players["round"].max()
    present = set(rival_players.loc[rival_players["round"] == last_round, "player"])
    numbers = rival_players.groupby("player")["number"].last().to_dict()
    key = season[season["PJ"] > 0].sort_values("MIN", ascending=False).head(KEY_PLAYERS)
    key_rows = pd.DataFrame(
        {
            "Dorsal": [numbers.get(p, "") for p in key.index],
            "Ficha": [describe_player(staff, rival, p) or "–" for p in key.index],
            "MIN/PJ": key["MIN/PJ"].to_numpy(),
            "PTS/PJ": key["PTS/PJ"].to_numpy(),
            "USO%": key["USO%"].to_numpy(),
            "TS%": key["TS%"].to_numpy(),
            "T3": [f"{int(r['T3M'])}/{int(r['T3A'])}" for _, r in key.iterrows()],
            "Perfil": key["Perfil"].to_numpy(),
            "Último partido": ["Sí" if p in present else "No" for p in key.index],
        },
        index=short_labels(key.index),
    )
    match = next(
        (m for m in upcoming if rival in (m["local"], m["visitor"])),
        None,
    )
    rows = [
        {
            "Cifra": m.label.split(" (")[0].capitalize(),
            "Lado": SIDE_LABELS[m.side],
            "Ataque": round(m.attacker.value, 1),
            "Permite": round(m.defender.value, 1),
            "Liga": round(m.average, 1),
            "Esperable": round(m.expected, 1),
            "Veredicto": VERDICT_LABELS[m.verdict],
            "Confianza": m.confidence or "–",
        }
        for m in items
    ]
    rotation = rotation_section(rival, tables, stints)
    similar = most_similar(tables["features"], rival, team_name, list(key.index[:5]))
    clutch = clutch_summary(tables["clutch"], rival)
    if not clutch.empty:
        clutch.index = short_labels(clutch.index)
    clutch_wins, clutch_losses = clutch_record(tables["clutch_games"], rival)
    links = connections(tables["baskets"], rival, top=3)
    if not links.empty:
        links = links.assign(Pasa=short_labels(links["Pasa"]), Anota=short_labels(links["Anota"]))
    expected_pace = (float(league.loc[team_name, "RITMO"]) + float(league.loc[rival, "RITMO"])) / 2
    league_pace = float(average["RITMO"])
    if expected_pace >= league_pace + 2:
        pace_tag = "partido rápido"
    elif expected_pace <= league_pace - 2:
        pace_tag = "partido lento"
    else:
        pace_tag = "ritmo medio"
    pace_scenario = (
        f"Ritmo esperado: ~{number(round(expected_pace))} posesiones "
        f"({pace_tag}; media de la liga {number(round(league_pace))})."
    )
    prediction = None
    if match is not None:
        result = forecast(tables["teams"], league["RITMO"], match["local"], match["visitor"])
        home = match["local"] == team_name
        own_points = result.home_points if home else result.away_points
        rival_points = result.away_points if home else result.home_points
        margin = result.margin if home else -result.margin
        probability = result.home_win if home else 1 - result.home_win
        prediction = {
            "own": int(round(own_points)),
            "rival": int(round(rival_points)),
            "margin": ("+" if margin > 0 else "") + number(round(margin, 1)),
            "probability": int(round(100 * probability)),
            "spread": number(round(result.sd, 1)),
            "method": "Eficiencia de cada equipo ajustada por rival y pista, ritmo medio de los "
            "dos y ventaja de jugar en casa. La incertidumbre es la desviación típica de los "
            "errores del modelo en los partidos jugados, con un mínimo de 11 puntos. Con pocos "
            "partidos es muy orientativo.",
        }
    away_miss = _format_away_absences(players, rival)
    role_changes = _format_role_changes(players, rival)
    foul_prone = {
        p
        for p, row in trouble.iterrows()
        if row["2 en la 1.ª parte"] >= 2 and row["2 en la 1.ª parte"] >= row["PJ"] / 2
    }
    locker_players = [
        {
            "number": numbers.get(p, ""),
            "name": short_name(p),
            "cue": _locker_cue(p, row, foul_prone),
        }
        for p, row in key.iterrows()
    ]
    raw_rules = [m for m in key_matchups(items)]
    locker_rules = [_plain_rule(describe(m, own_name, rival_name)) for m in raw_rules[:3]]
    if len(locker_rules) < 3:
        for idea in insights.ideas:
            if len(locker_rules) >= 3:
                break
            locker_rules.append(_plain_rule(idea.text))
    return {
        "similar": similar,
        "similar_method": "Por su papel en el equipo, no por su acierto: uso, reparto de "
        "tiros (triples, cerca del aro), asistencias, rebotes, pérdidas y tiros libres por 40 "
        "minutos, comparados con todos los jugadores de la liga con 60 minutos o más. Entre "
        "paréntesis, los rasgos que comparten.",
        "forecast": prediction,
        "rival": rival_name,
        "rival_slug": slug(rival),
        "match": match,
        "date": match_date(match) if match else None,
        "home": match is not None and match["local"] == team_name,
        "keys": [_matchup_item(m, own_name, rival_name) for m in key_matchups(items)],
        "attack": [
            _matchup_item(m, own_name, rival_name)
            for m in items
            if m.side == "ataque" and m.verdict
        ],
        "defense": [
            _matchup_item(m, own_name, rival_name)
            for m in items
            if m.side == "defensa" and m.verdict
        ],
        "matchups": table(pd.DataFrame(rows).set_index("Cifra"), "Cifra") if rows else "",
        "stop": insights.players,
        "fouls": fouls,
        "ideas": insights.ideas,
        "key_players": table(key_rows, "Jugador"),
        "starters": rotation["starters"],
        "closers": rotation["closers"],
        "missed_last": rotation["missed_last"],
        "rival_out": unavailable(staff, rival),
        "own_out": unavailable(staff, team_name),
        "rival_games": int(league.loc[rival, "PJ"]),
        "own_games": int(league.loc[team_name, "PJ"]),
        "pace_scenario": pace_scenario,
        "clutch": table(clutch.head(4), "Jugador") if not clutch.empty else "",
        "clutch_record": f"{clutch_wins}-{clutch_losses}",
        "clutch_games": clutch_wins + clutch_losses,
        "connections": table(links.set_index("Pasa"), "Pasa") if not links.empty else "",
        "lineups": lineup_table(lineup_summary(stints), numbers, with_names=True, top=5),
        "away_absences": away_miss if (match is None or match["local"] == team_name) else [],
        "role_changes": role_changes,
        "locker_rules": locker_rules,
        "locker_players": locker_players,
    }


def _percentile_bars(league: pd.DataFrame, team_name: str) -> list[dict]:
    """Barras de percentil (0-100) del equipo frente a la liga para los 8 indicadores clave."""
    team_ranks = ranks(league, team_name)
    n = len(league)
    labels = [
        ("ORtg", "Ataque (ORtg)"),
        ("DRtg", "Defensa (DRtg)"),
        ("NETO", "Neto"),
        ("RITMO", "Ritmo"),
        ("eFG%", "Tiro (eFG%)"),
        ("PER%", "Pérdidas (PER%)"),
        ("RO%", "Rebote of. (RO%)"),
        ("TL/TC", "Tiros libres"),
    ]
    bars = []
    for col, label in labels:
        r = int(team_ranks[col])
        pct = round(100 * (n - r) / max(n - 1, 1)) if n > 1 else 50
        tier = "good" if pct >= 67 else ("bad" if pct <= 33 else "mid")
        bars.append(
            {
                "label": label,
                "value": number(league.loc[team_name, col]),
                "rank": r,
                "n": n,
                "pct": pct,
                "tier": tier,
            }
        )
    return bars


def team_page(team_name, all_matches, tables, stints, league, average, own_team) -> dict:
    """Datos de la página de scouting de un equipo de la liga."""
    players, shots = tables["players"], tables["shots"]
    team_shots = shots[shots["team"] == team_name]
    row = league.loc[team_name]
    factors = pd.DataFrame(
        {
            display_name(team_name): [
                row["RITMO"], row["ORtg"], row["eFG%"], row["PER%"], row["RO%"], row["TL/TC"],
            ],
            "Media de la liga": [
                average["RITMO"], average["ORtg"], average["eFG%"], average["PER%"],
                average["RO%"], average["TL/TC"],
            ],
            "Permite a sus rivales": [
                row["RITMO"], row["DRtg"], row["eFG% rival"], row["PER% rival"],
                row["RO% rival"], row["TL/TC rival"],
            ],
        },
        index=FACTOR_ROWS,
    )  # fmt: skip
    season = (
        player_season(players, team_name)
        .join(player_usage(players, tables["teams"], team_name))
        .join(player_profiles(players, shots, team_name).drop(columns="TCA"))
        .join(assisted_shares(tables["baskets"], team_name)[["% asistidas"]])
    )
    insights = insights_for(team_name, tables, league, average, season)
    numbers = players[players["team"] == team_name].groupby("player")["number"].last().to_dict()
    player_charts = []
    for player, info in season.sort_values("TCA", ascending=False).head(TOP_SHOOTERS).iterrows():
        player_shots = team_shots[team_shots["player"] == player]
        if player_shots.empty:
            continue
        made = int(player_shots["made"].sum())
        profile = info["Perfil"].lower()
        player_charts.append(
            {
                "name": display_name(player),
                "number": numbers.get(player, ""),
                "summary": f"{made}/{len(player_shots)} tiros de campo · perfil {profile}",
                "chart": charts.to_html(charts.shot_chart(player_shots, height=420)),
                "zones": table(zone_summary(player_shots), "Zona"),
            }
        )
    season = season[SCOUTING_COLUMNS]
    season.index = short_labels(season.index)
    results = []
    for match, _, _ in all_matches:
        if not involves(match, team_name):
            continue
        home = match["local"] == team_name
        own = match["local_score"] if home else match["visitor_score"]
        other = match["visitor_score"] if home else match["local_score"]
        results.append(
            {
                "round": match["round"],
                "rival": display_name(match["visitor"] if home else match["local"]),
                "where": "Casa" if home else "Fuera",
                "score": f"{own}-{other}",
                "won": own > other,
                "link": f"../partidos/{match['id']}.html" if involves(match, own_team) else None,
            }
        )
    ha_split = home_away_split(tables["teams"], team_name)
    away_miss = _format_away_absences(players, team_name)
    role_changes = _format_role_changes(players, team_name)
    pbp_poss = possession_summary(tables["possessions"], team_name)
    shot_quality = shot_quality_summary(team_shots, shots).to_frame().T
    shot_quality.index = [display_name(team_name)]
    return {
        **quarters_and_origins(tables, team_name),
        **rotation_section(team_name, tables, stints),
        **ball_section(team_name, tables),
        "pbp_possessions": table(pbp_poss, "Situación") if not pbp_poss.empty else "",
        "shot_quality": table(shot_quality, "Equipo") if not team_shots.empty else "",
        "zone_court": charts.zone_court_svg(team_shots, shots),
        "percentiles": _percentile_bars(league, team_name),
        "home_away": table(ha_split, "Pista") if not ha_split.empty else "",
        "away_absences": away_miss,
        "role_changes": role_changes,
        "insights": insights,
        "name": display_name(team_name),
        "slug": slug(team_name),
        "is_own": team_name == own_team,
        "preview_link": f"../previas/{slug(team_name)}.html",
        "record": f"{int(row['V'])}-{int(row['D'])}",
        "ranks": ranks(league, team_name),
        "n_teams": len(league),
        "factors": table(factors.round(1)),
        "players": table(season, "Jugador"),
        "shots": charts.to_html(charts.shot_chart(team_shots)),
        "zones": table(zone_summary(team_shots), "Zona"),
        "player_charts": player_charts,
        "lineups": lineup_table(lineup_summary(stints), numbers),
        "legend": legend(numbers),
        "results": results,
    }


# Columnas de la tabla del equipo en la página de temporadas.
SEASON_COLUMNS = ["PJ", "V", "D", "Puesto", *TEAM_METRICS]


def seasons_page(past: dict, tables: dict, team_name: str) -> dict:
    """El equipo temporada a temporada y los jugadores que siguen (metrics/seasons.py)."""
    seasons = {**past, CURRENT_SEASON: {"players": tables["players"], "teams": tables["teams"]}}
    summary = team_seasons({s: t["teams"] for s, t in seasons.items()}, team_name)
    rows = []
    for season, row in summary.iterrows():
        values = [str(int(row[c])) for c in ("PJ", "V", "D")]
        values.append(f"{int(row['Puesto'])}.º de {int(row['equipos'])}")
        values += [f"{number(row[c])} ({int(row[f'{c} puesto'])}.º)" for c in TEAM_METRICS]
        rows.append({"season": season, "current": season == CURRENT_SEASON, "values": values})
    players = []
    for player in returning_players(seasons, CURRENT_SEASON, team_name):
        shown = player["table"].copy()
        shown[["PJ", "T3A"]] = shown[["PJ", "T3A"]].astype(int)
        players.append({**player, "name": display_name(player["player"]), "table": table(shown)})
    return {
        "season_columns": SEASON_COLUMNS,
        "season_rows": rows,
        "has_past": len(summary) > 1,
        "current_season": CURRENT_SEASON,
        "season_chart": charts.to_html(charts.season_ratings(summary)),
        "returning": players,
    }


def build_site(
    raw_dir: Path = RAW_DIR, out_dir: Path = SITE_DIR, team_name: str = TEAM_NAME
) -> list[Path]:
    """Genera la web y devuelve las páginas creadas."""
    all_matches = list(iter_matches(raw_dir))
    own_matches = [m for m in all_matches if involves(m[0], team_name)]
    upcoming_file = raw_dir / "upcoming.json"
    upcoming = (
        json.loads(upcoming_file.read_text(encoding="utf-8")) if upcoming_file.exists() else []
    )
    tables = build_tables(raw_dir)
    tables["shots"] = add_zones(tables["shots"])
    tables["origins"] = pd.DataFrame([row for m in all_matches for row in origin_rows(*m)])
    tables["possessions"] = pd.DataFrame([row for m in all_matches for row in possession_rows(*m)])
    tables["turnovers"] = pd.DataFrame([row for m in all_matches for row in turnover_rows(*m)])
    tables["live_share"] = live_share(tables["turnovers"])
    tables["baskets"] = pd.DataFrame([row for m in all_matches for row in basket_rows(*m)])
    fouls = [foul_rows(*m) for m in all_matches]
    tables["fouls"] = pd.DataFrame([row for players, _ in fouls for row in players])
    tables["bonus"] = pd.DataFrame([row for _, bonus in fouls for row in bonus])
    clutch = [clutch_rows(*m) for m in all_matches]
    tables["clutch"] = pd.DataFrame([row for players, _ in clutch for row in players])
    tables["clutch_games"] = pd.DataFrame([row for _, games in clutch for row in games])
    tables["timeouts"] = pd.DataFrame([row for m in all_matches for row in timeout_rows(*m)])
    teams_in_league = sorted(tables["teams"]["team"].unique())
    usage = pd.concat(
        {team: player_usage(tables["players"], tables["teams"], team) for team in teams_in_league}
    )
    tables["features"] = player_features(tables["players"], tables["shots"], usage)
    tables["spread"] = league_spread(team_games(tables["teams"]))
    past = past_seasons(raw_dir / "history")
    tables["shooting"] = shooting_baseline(
        tables["players"], shooting_history(past_players(seasons=past))
    )
    league = league_table(tables["teams"])
    average = league_average(tables["teams"])
    stints = {
        team: pd.DataFrame(
            [row for m in all_matches if involves(m[0], team) for row in stint_rows(*m, team)]
        )
        for team in league.index
    }

    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape())
    env.filters["format_insight"] = format_insight
    next_rival = next_rival_of(upcoming, team_name)
    common = {
        "next_preview": f"previas/{slug(next_rival)}.html" if next_rival else None,
        "team_name": display_name(team_name),
        "own_slug": slug(team_name),
        "last_round": max((m["round"] for m, _, _ in own_matches), default=0),
        "generated": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "n_games": len(own_matches),
        "n_league_games": len(all_matches),
        "glossary": ENTRIES,
        # Dentro de un <script>, "</" cerraría la etiqueta antes de tiempo.
        "glossary_json": json.dumps(TERMS, ensure_ascii=False).replace("</", "<\\/"),
    }
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "partidos").mkdir(parents=True)
    (out_dir / "equipos").mkdir()
    (out_dir / "previas").mkdir()
    (out_dir / "comunicacion").mkdir()
    static_files = (
        "style.css",
        "glossary.js",
        "players.js",
        "comparison.js",
        "visits.js",
        "page.js",
        "tables.js",
    )
    for static_file in static_files:
        shutil.copy(HERE / "static" / static_file, out_dir / static_file)
    # Fuentes y librería de gráficos desde el propio hosting: sin peticiones a Google ni a la
    # web de plotly, que verían la IP de quien visita la web.
    shutil.copytree(HERE / "static" / "fonts", out_dir / "fonts")
    (out_dir / "plotly.min.js").write_text(get_plotlyjs(), encoding="utf-8")
    # Cada página enlaza el CSS y los scripts con su huella (style.css?v=...): si cambian, cambia
    # la dirección y el navegador no puede usar la copia vieja que tenga guardada.
    common["v"] = {name: asset_version(out_dir / name) for name in (*static_files, "plotly.min.js")}
    # Caché del navegador en el hosting: las páginas se comprueban siempre (ver HTACCESS).
    (out_dir / ".htaccess").write_text(HTACCESS, encoding="utf-8")
    # Diario de visitas: receptor (con el aviso por Telegram), informe privado y sus piezas
    # comunes. Se ejecutan en el hosting, que admite PHP.
    for php_file in ("registrar.php", "informe.php", "comun.php"):
        shutil.copy(HERE / "php" / php_file, out_dir / php_file)

    pages: list[Path] = []

    def render(path: Path, template: str, root: str, **context) -> None:
        html = env.get_template(template).render(**common, root=root, **context)
        path.write_text(html, encoding="utf-8")
        pages.append(path)

    season = season_page(own_matches, tables, stints[team_name], team_name, upcoming)
    render(out_dir / "index.html", "season.html.j2", "", active="season", charts=True, **season)
    render(out_dir / "partidos.html", "games.html.j2", "", active="games", **season)
    render(out_dir / "liga.html", "league.html.j2", "", active="league", **season)
    render(
        out_dir / "jugadores.html",
        "players.html.j2",
        "",
        active="players",
        **players_page(tables, stints[team_name], team_name, past),
    )
    render(
        out_dir / "temporadas.html",
        "seasons.html.j2",
        "",
        active="seasons",
        charts=True,
        **seasons_page(past, tables, team_name),
    )
    render(
        out_dir / "comparativa.html",
        "comparison.html.j2",
        "",
        active="league",
        **comparison_page(tables, team_name, upcoming),
    )
    min_scouting_min = 60 if tables["players"].groupby("player")["MIN"].sum().max() >= 60 else 0
    scouting_df = league_player_explorer(tables, min_minutes=min_scouting_min)
    render(
        out_dir / "captacion.html",
        "scouting.html.j2",
        "",
        active="league",
        table=table(scouting_df, "Jugador") if not scouting_df.empty else "",
        min_minutes=min_scouting_min,
        n_players=len(scouting_df),
    )
    latest_id = own_matches[-1][0]["id"] if own_matches else None
    for match, stats, moves in own_matches:
        ctx = match_page(match, stats, moves, tables, stints[team_name], team_name)
        is_latest = match["id"] == latest_id
        render(
            out_dir / "partidos" / f"{match['id']}.html",
            "match.html.j2",
            "../",
            active="games",
            charts=True,
            is_latest=is_latest,
            **ctx,
        )
        if is_latest:
            render(
                out_dir / "comunicacion" / "ultimo-partido.html",
                "public_card.html.j2",
                "../",
                active=None,
                charts=True,
                **ctx,
            )
    staff = load_staff()
    league_players = sorted({display_name(p) for p in tables["players"]["player"]})
    for rival in league.index:
        if rival == team_name:
            continue
        context = preview_page(
            rival, tables, stints[rival], league, average, team_name, upcoming, staff
        )
        # Resumen redactado por IA: solo para el próximo rival y si está activado.
        if rival == next_rival:
            context["ai_report"] = ai_report.report_for(
                context, display_name(team_name), slug(rival), league_players
            )
            context["ai_model"] = ai_report.MODEL
        render(
            out_dir / "previas" / f"{slug(rival)}.html",
            "preview.html.j2",
            "../",
            active="preview" if rival == next_rival else None,
            **context,
        )
        render(
            out_dir / "previas" / f"{slug(rival)}-vestuario.html",
            "locker.html.j2",
            "../",
            active="preview" if rival == next_rival else None,
            **context,
        )
    for team in league.index:
        render(
            out_dir / "equipos" / f"{slug(team)}.html",
            "team.html.j2",
            "../",
            active="league",
            charts=True,
            **team_page(team, all_matches, tables, stints[team], league, average, team_name),
        )
    search_index = [
        {"label": "Resumen de temporada", "sub": "Portada", "url": "index.html"},
        {"label": "Jugadores", "sub": "Plantilla propia", "url": "jugadores.html"},
        {"label": "Comparativa", "sub": "Cara a cara", "url": "comparativa.html"},
        {"label": "Captación", "sub": "Explorador de liga", "url": "captacion.html"},
        {"label": "Temporadas", "sub": "Histórico", "url": "temporadas.html"},
        {"label": "Liga", "sub": "Clasificación avanzada", "url": "liga.html"},
    ]
    for match, _, _ in own_matches:
        search_index.append(
            {
                "label": match_title(match),
                "sub": f"Jornada {match['round']}",
                "url": f"partidos/{match['id']}.html",
            }
        )
    for team in league.index:
        t_name = display_name(team)
        t_slug = slug(team)
        search_index.append(
            {"label": t_name, "sub": "Informe de equipo", "url": f"equipos/{t_slug}.html"}
        )
        if team != team_name:
            search_index.append(
                {
                    "label": f"Previa · {t_name}",
                    "sub": "Scouting prepartido",
                    "url": f"previas/{t_slug}.html",
                }
            )
            search_index.append(
                {
                    "label": f"Vestuario · {t_name}",
                    "sub": "Hoja de jugadores",
                    "url": f"previas/{t_slug}-vestuario.html",
                }
            )
    (out_dir / "search.json").write_text(
        json.dumps(search_index, ensure_ascii=False), encoding="utf-8"
    )
    return pages
