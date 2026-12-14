"""Gráficos interactivos con plotly: mapa de tiros y evolución del marcador.

El mapa de tiros dibuja media cancha FIBA en metros, con el aro abajo:
eje horizontal = ancho de la cancha (0-15 m), eje vertical = distancia a la línea de fondo.
"""

import math

import pandas as pd
import plotly.graph_objects as go

from leioa_stats.metrics.lineups import elapsed_seconds
from leioa_stats.metrics.shots import BASKET_X, COURT_LENGTH, COURT_WIDTH, zone_summary
from leioa_stats.validate import POINTS

MADE_COLOR = "#15803d"
MISSED_COLOR = "#64748b"
LINE_COLOR = "#94a3b8"
TEAM_COLOR = "#1d4ed8"
RIVAL_COLOR = "#64748b"
LEAD_COLOR = "#15803d"
TRAIL_COLOR = "#dc2626"

HALF_COURT = COURT_LENGTH / 2
BASKET = (COURT_WIDTH / 2, BASKET_X / 100 * COURT_LENGTH)  # (7,5 m; 1,575 m)
THREE_POINT_RADIUS = 6.75
CORNER_THREE_OFFSET = 0.9  # distancia del triple de esquina a la banda
PAINT_WIDTH, PAINT_DEPTH = 4.9, 5.8
FREE_THROW_RADIUS = 1.8

CONFIG = {"displayModeBar": False, "responsive": True}


def _arc(cx: float, cy: float, r: float, start: float, end: float, n: int = 60) -> str:
    """Trazo SVG de un arco (ángulos en grados, 0 = derecha, 90 = hacia el medio campo)."""
    points = [
        (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
        for a in [start + (end - start) * i / n for i in range(n + 1)]
    ]
    return "M " + " L ".join(f"{x:.3f},{y:.3f}" for x, y in points)


def court_shapes() -> list[dict]:
    """Líneas de media cancha FIBA."""
    line = {"color": LINE_COLOR, "width": 1.5}
    bx, by = BASKET
    # El arco del triple se une al tramo recto de las esquinas.
    corner_x = COURT_WIDTH / 2 - CORNER_THREE_OFFSET
    corner_angle = math.degrees(math.acos(corner_x / THREE_POINT_RADIUS))
    corner_y = by + THREE_POINT_RADIUS * math.sin(math.radians(corner_angle))
    left, right = CORNER_THREE_OFFSET, COURT_WIDTH - CORNER_THREE_OFFSET
    paint_left = bx - PAINT_WIDTH / 2
    return [
        {"type": "rect", "x0": 0, "y0": 0, "x1": COURT_WIDTH, "y1": HALF_COURT, "line": line},
        {
            "type": "rect",
            "x0": paint_left,
            "y0": 0,
            "x1": paint_left + PAINT_WIDTH,
            "y1": PAINT_DEPTH,
            "line": line,
        },
        {"type": "path", "path": _arc(bx, PAINT_DEPTH, FREE_THROW_RADIUS, 0, 180), "line": line},
        {"type": "line", "x0": left, "y0": 0, "x1": left, "y1": corner_y, "line": line},
        {"type": "line", "x0": right, "y0": 0, "x1": right, "y1": corner_y, "line": line},
        {
            "type": "path",
            "path": _arc(bx, by, THREE_POINT_RADIUS, corner_angle, 180 - corner_angle),
            "line": line,
        },
        {"type": "path", "path": _arc(bx, by, 1.25, 0, 180), "line": line},
        {"type": "line", "x0": bx - 0.9, "y0": 1.2, "x1": bx + 0.9, "y1": 1.2, "line": line},
        {
            "type": "circle",
            "x0": bx - 0.225,
            "y0": by - 0.225,
            "x1": bx + 0.225,
            "y1": by + 0.225,
            "line": {"color": "#e67e22", "width": 2},
        },
        {"type": "path", "path": _arc(bx, HALF_COURT, 1.8, 180, 360), "line": line},
    ]


def shot_chart(shots: pd.DataFrame, title: str = "", height: int = 520) -> go.Figure:
    """Mapa de tiros. Necesita las columnas de parse.shot_rows y la distancia de add_zones."""
    fig = go.Figure()
    for made, name, color, symbol in (
        (True, "Anotado", MADE_COLOR, "circle"),
        (False, "Fallado", MISSED_COLOR, "x"),
    ):
        df = shots[shots["made"] == made]
        fig.add_trace(
            go.Scatter(
                x=df["y"] / 100 * COURT_WIDTH,
                # Los tiros desde más allá de medio campo se dibujan pegados a la línea central.
                y=(df["x"] / 100 * COURT_LENGTH).clip(upper=HALF_COURT - 0.2),
                mode="markers",
                name=f"{name} ({len(df)})",
                marker={"color": color, "symbol": symbol, "size": 9, "opacity": 0.75},
                customdata=df[["player", "value", "distance", "period"]].to_numpy(),
                hovertemplate=(
                    "%{customdata[0]}<br>Tiro de %{customdata[1]}, a %{customdata[2]:.1f} m"
                    "<br>Cuarto %{customdata[3]}<extra></extra>"
                ),
            )
        )
    fig.update_layout(
        title=title or None,
        shapes=court_shapes(),
        xaxis={"range": [-0.3, COURT_WIDTH + 0.3], "visible": False, "fixedrange": True},
        yaxis={
            "range": [-0.3, HALF_COURT + 0.3],
            "visible": False,
            "scaleanchor": "x",
            "fixedrange": True,
        },
        legend={"orientation": "h", "y": -0.02},
        margin={"l": 5, "r": 5, "t": 40 if title else 5, "b": 5},
        plot_bgcolor="rgba(148, 163, 184, 0.08)",
        paper_bgcolor="rgba(0,0,0,0)",
        font={"color": "#64748b"},
        height=height,
    )
    return fig


def zone_court_svg(shots: pd.DataFrame, league_shots: pd.DataFrame | None = None) -> str:
    """Cancha SVG de media pista coloreada por acierto de cada zona frente a la liga."""
    if shots.empty:
        return ""
    own = zone_summary(shots)
    ref = (
        zone_summary(league_shots) if league_shots is not None and not league_shots.empty else None
    )

    def zone_style(zone_name: str) -> tuple[str, str, str]:
        row = own.loc[zone_name]
        tca, tcm = int(row["TCA"]), int(row["TCM"])
        pct = row["%"]
        if tca == 0 or pd.isna(pct):
            return "rgba(148,163,184,0.12)", "–", "0/0"
        base = ref.loc[zone_name, "%"] if ref is not None else 45.0
        diff = float(pct) - (float(base) if pd.notna(base) else 45.0)
        if diff >= 3.0:
            fill = "rgba(21, 128, 61, 0.28)"
        elif diff <= -3.0:
            fill = "rgba(185, 28, 28, 0.24)"
        else:
            fill = "rgba(29, 78, 216, 0.16)"
        return fill, f"{pct:.1f}".replace(".", ",") + " %", f"{tcm}/{tca}"

    rim_fill, rim_pct, rim_vol = zone_style("Cerca del aro")
    mid_fill, mid_pct, mid_vol = zone_style("Media distancia")
    cor_fill, cor_pct, cor_vol = zone_style("Triple de esquina")
    top_fill, top_pct, top_vol = zone_style("Triple frontal")

    return (
        '<svg class="zone-court" viewBox="0 0 300 280" role="img" '
        'aria-label="Mapa de calor por zonas de tiro">'
        # Fondo media cancha (15m x 14m escalado x20)
        '<rect x="5" y="5" width="290" height="270" rx="6" fill="var(--card-alt)" '
        'stroke="var(--border)" stroke-width="1.5"/>'
        # Triple frontal (zona exterior superior)
        f'<path d="M23,65 L23,275 L277,275 L277,65 A135,135 0 0,1 23,65 Z" fill="{top_fill}"/>'
        # Triple de esquina (bandas laterales bajas)
        f'<rect x="5" y="5" width="18" height="60" fill="{cor_fill}"/>'
        f'<rect x="277" y="5" width="18" height="60" fill="{cor_fill}"/>'
        # Media distancia (interior del arco fuera del aro)
        f'<path d="M23,5 L277,5 L277,65 A135,135 0 0,1 23,65 Z" fill="{mid_fill}"/>'
        # Cerca del aro
        f'<circle cx="150" cy="36" r="60" fill="{rim_fill}"/>'
        # Líneas FIBA
        '<rect x="101" y="5" width="98" height="116" fill="none" stroke="var(--muted)" '
        'stroke-width="1.2" opacity="0.7"/>'
        '<path d="M23,5 L23,65 A135,135 0 0,0 277,65 L277,5" fill="none" '
        'stroke="var(--muted)" stroke-width="1.5"/>'
        '<circle cx="150" cy="36" r="5" fill="none" stroke="var(--warn)" stroke-width="2"/>'
        # Etiquetas por zona
        '<g text-anchor="middle" font-family="Barlow, sans-serif">'
        f'<text x="150" y="70" font-size="13" font-weight="700" fill="var(--text)">{rim_pct}</text>'
        f'<text x="150" y="84" font-size="10" fill="var(--muted)">Aro · {rim_vol}</text>'
        '<text x="150" y="138" font-size="13" font-weight="700" '
        f'fill="var(--text)">{mid_pct}</text>'
        f'<text x="150" y="152" font-size="10" fill="var(--muted)">Media · {mid_vol}</text>'
        '<text x="150" y="218" font-size="13" font-weight="700" '
        f'fill="var(--text)">{top_pct}</text>'
        f'<text x="150" y="232" font-size="10" fill="var(--muted)">Triple · {top_vol}</text>'
        f'<text x="48" y="34" font-size="11" font-weight="700" fill="var(--text)">{cor_pct}</text>'
        f'<text x="48" y="46" font-size="9" fill="var(--muted)">Esq. {cor_vol}</text>'
        "</g></svg>"
    )


def score_timeline(
    stats: dict, moves: list[dict], team_name: str, runs: list[dict] | None = None
) -> go.Figure:
    """Diferencia en el marcador a lo largo del partido (positiva = gana el equipo)."""
    home = next(t for t in stats["teams"] if t["teamIdIntern"] == stats["localId"])
    sign = 1 if home["name"] == team_name else -1
    durations = stats["periodDurationList"]
    times, diffs, labels = [0.0], [0], ["0-0"]
    for move in moves:
        if move["idMove"] not in POINTS:
            continue
        local, visitor = (int(v) for v in move["score"].split("-"))
        times.append(elapsed_seconds(move, durations) / 60)
        diffs.append(sign * (local - visitor))
        labels.append(move["score"])
    pos_y = [max(0, d) for d in diffs]
    neg_y = [min(0, d) for d in diffs]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=times,
            y=pos_y,
            mode="lines",
            line={"shape": "hv", "color": LEAD_COLOR, "width": 2},
            fill="tozeroy",
            fillcolor="rgba(21, 128, 61, 0.20)",
            customdata=labels,
            hovertemplate="Minuto %{x:.1f}<br>Marcador %{customdata}<extra></extra>",
            name="Ventaja",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=times,
            y=neg_y,
            mode="lines",
            line={"shape": "hv", "color": TRAIL_COLOR, "width": 2},
            fill="tozeroy",
            fillcolor="rgba(220, 38, 38, 0.18)",
            customdata=labels,
            hovertemplate="Minuto %{x:.1f}<br>Marcador %{customdata}<extra></extra>",
            name="Desventaja",
        )
    )
    quarter_ends = [sum(durations[: i + 1]) for i in range(len(durations) - 1)]
    for end in quarter_ends:
        fig.add_vline(x=end, line={"color": LINE_COLOR, "dash": "dot", "width": 1})
    if runs:
        for run in runs:
            x0 = run["start_sec"] / 60
            x1 = min(sum(durations), x0 + 3.0)
            color = (
                "rgba(21, 128, 61, 0.10)" if run["side"] == "favor" else "rgba(220, 38, 38, 0.10)"
            )
            fig.add_vrect(x0=x0, x1=x1, fillcolor=color, line_width=0)
    fig.add_hline(y=0, line={"color": LINE_COLOR, "width": 1})
    fig.update_layout(
        xaxis={"title": "Minuto", "range": [0, sum(durations)], "fixedrange": True},
        yaxis={"title": "Diferencia de puntos", "fixedrange": True, "zeroline": False},
        margin={"l": 50, "r": 10, "t": 10, "b": 40},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#64748b"},
        height=280,
        showlegend=False,
    )
    return fig


def minute_heatmap(shares: pd.DataFrame, names: list[str]) -> go.Figure:
    """Mapa de minutos: jugadores en filas, minutos de juego en columnas, % de partidos en
    pista en cada minuto (metrics/rotation.minute_shares)."""
    fig = go.Figure(
        go.Heatmap(
            z=(100 * shares).round().to_numpy(),
            x=list(shares.columns),
            y=names,
            zmin=0,
            zmax=100,
            colorscale=[[0, "#fbf7ef"], [1, TEAM_COLOR]],
            showscale=False,
            hovertemplate="%{y}<br>Minuto %{x}: en pista en el %{z} % de los partidos"
            "<extra></extra>",
        )
    )
    for end in (10, 20, 30):
        fig.add_vline(x=end + 0.5, line={"color": LINE_COLOR, "dash": "dot", "width": 1})
    fig.update_layout(
        xaxis={"title": "Minuto", "fixedrange": True, "tickvals": [1, 10, 20, 30, 40]},
        yaxis={"autorange": "reversed", "fixedrange": True},
        margin={"l": 10, "r": 10, "t": 10, "b": 40},
        paper_bgcolor="rgba(0,0,0,0)",
        height=60 + 24 * len(names),
    )
    fig.update_yaxes(automargin=True)
    return fig


def to_html(fig: go.Figure) -> str:
    """HTML del gráfico sin la librería plotly.js, que la página carga una sola vez."""
    return fig.to_html(full_html=False, include_plotlyjs=False, config=CONFIG)


def season_ratings(seasons: pd.DataFrame) -> go.Figure:
    """Ataque y defensa del equipo en cada temporada frente a la media de la liga de ese año
    (filas de metrics/seasons.team_seasons)."""
    names = list(seasons.index)
    lines = [
        ("Ataque (ORtg)", "ORtg", TEAM_COLOR, "solid"),
        ("Defensa (DRtg, encajados)", "DRtg", RIVAL_COLOR, "solid"),
        ("Media de la liga", "ORtg liga", LINE_COLOR, "dot"),
    ]
    fig = go.Figure(
        [
            go.Scatter(
                x=names,
                y=seasons[column].astype(float),
                name=name,
                mode="lines+markers",
                line={"color": color, "dash": dash, "width": 2},
                hovertemplate="%{x}: %{y:.1f} puntos por 100 posesiones<extra>" + name + "</extra>",
            )
            for name, column, color, dash in lines
        ]
    )
    fig.update_layout(
        xaxis={"fixedrange": True, "type": "category"},
        yaxis={"title": "Puntos por 100 posesiones", "fixedrange": True},
        legend={"orientation": "h", "y": -0.2},
        margin={"l": 50, "r": 10, "t": 10, "b": 40},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=320,
    )
    return fig
