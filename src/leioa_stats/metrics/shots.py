"""Zonas de tiro a partir de las coordenadas del mapa de tiros.

Las coordenadas vienen normalizadas de 0 a 100 sobre una cancha FIBA de 28 × 15 m,
siempre atacando hacia el aro de la izquierda. Calibrado con los partidos 99138 y 99148:
ningún tiro de 2 pasa de 6,74 m y ningún triple baja de 6,81 m (la línea está a 6,75 m).
"""

import numpy as np
import pandas as pd

COURT_LENGTH = 28.0
COURT_WIDTH = 15.0
# El aro está a 1,575 m de la línea de fondo, en el centro de la cancha.
BASKET_X = 1.575 / COURT_LENGTH * 100
BASKET_Y = 50.0

NEAR_BASKET_METERS = 3.0
# El triple de esquina es el tramo recto de la línea, hasta 2,99 m de la línea de fondo.
CORNER_DEPTH_METERS = 2.99

ZONES = ["Cerca del aro", "Media distancia", "Triple de esquina", "Triple frontal"]


def distance_to_basket(x: pd.Series, y: pd.Series) -> pd.Series:
    """Distancia al aro en metros."""
    dx = (x - BASKET_X) / 100 * COURT_LENGTH
    dy = (y - BASKET_Y) / 100 * COURT_WIDTH
    return np.hypot(dx, dy)


def add_zones(shots: pd.DataFrame) -> pd.DataFrame:
    """Añade la distancia y la zona. Si es de 2 o de 3 lo dice la anotación, no la geometría."""
    shots = shots.copy()
    shots["distance"] = distance_to_basket(shots["x"], shots["y"]).round(2)
    depth = shots["x"] / 100 * COURT_LENGTH
    shots["zone"] = np.select(
        [
            (shots["value"] == 2) & (shots["distance"] < NEAR_BASKET_METERS),
            shots["value"] == 2,
            depth <= CORNER_DEPTH_METERS,
        ],
        ZONES[:3],
        default=ZONES[3],
    )
    return shots


def zone_summary(shots: pd.DataFrame) -> pd.DataFrame:
    """Intentos, acierto, puntos por tiro y reparto por zona."""
    grouped = add_zones(shots).groupby("zone")
    summary = pd.DataFrame(
        {
            "TCA": grouped.size(),
            "TCM": grouped["made"].sum(),
            "PTS": grouped.apply(lambda g: (g["value"] * g["made"]).sum(), include_groups=False),
        }
    ).reindex(ZONES, fill_value=0)
    attempts = summary["TCA"].where(summary["TCA"] > 0)
    summary["%"] = (100 * summary["TCM"] / attempts).round(1)
    summary["PTS/tiro"] = (summary["PTS"] / attempts).round(2)
    summary["% de los tiros"] = (100 * summary["TCA"] / summary["TCA"].sum()).round(1)
    return summary


def add_expected_efg(shots: pd.DataFrame, baseline: pd.DataFrame | None = None) -> pd.DataFrame:
    """Asigna a cada tiro el acierto esperable (xEFG) según su zona y distancia."""
    ref = add_zones(baseline if baseline is not None and not baseline.empty else shots)
    ref = ref.assign(
        efg=lambda d: np.where(d["made"], np.where(d["value"] == 3, 1.5, 1.0), 0.0),
        dist_bin=pd.cut(ref["distance"], bins=[0, 1.5, 3.0, 5.0, 6.75, 100], include_lowest=True),
    )
    table = ref.groupby(["zone", "dist_bin"], observed=True)["efg"].mean()
    zone_avg = ref.groupby("zone")["efg"].mean()
    target = add_zones(shots).assign(
        efg=lambda d: np.where(d["made"], np.where(d["value"] == 3, 1.5, 1.0), 0.0),
        dist_bin=lambda d: pd.cut(
            d["distance"], bins=[0, 1.5, 3.0, 5.0, 6.75, 100], include_lowest=True
        ),
    )
    target["xEFG"] = [
        table.get((z, b), zone_avg.get(z, 0.45))
        for z, b in zip(target["zone"], target["dist_bin"], strict=False)
    ]
    return target


def shot_quality_summary(shots: pd.DataFrame, baseline: pd.DataFrame | None = None) -> pd.Series:
    """Resume selección de tiro (xEFG%) y ejecución sobre lo esperable (eFG% − xEFG%)."""
    if shots.empty:
        return pd.Series(
            {"TCA": 0, "eFG%": float("nan"), "xEFG%": float("nan"), "Dif.": float("nan")}
        )
    enriched = add_expected_efg(shots, baseline)
    efg = 100 * enriched["efg"].mean()
    xefg = 100 * enriched["xEFG"].mean()
    return pd.Series(
        {
            "TCA": int(len(enriched)),
            "eFG%": round(efg, 1),
            "xEFG%": round(xefg, 1),
            "Dif.": round(efg - xefg, 1),
        }
    )


def side_asymmetry(shots: pd.DataFrame) -> pd.DataFrame:
    """Reparto y acierto entre lado derecho e izquierdo de la pista (excluye el centro)."""
    if shots.empty:
        return pd.DataFrame()
    enriched = add_zones(shots).assign(
        efg=lambda d: np.where(d["made"], np.where(d["value"] == 3, 1.5, 1.0), 0.0)
    )
    # Atacando hacia la izquierda (y=50 centro): y < 42 es derecha del atacante; y > 58 izquierda.
    sides = {
        "Derecha": enriched[enriched["y"] < 42],
        "Centro": enriched[(enriched["y"] >= 42) & (enriched["y"] <= 58)],
        "Izquierda": enriched[enriched["y"] > 58],
    }
    total = len(enriched)
    rows = {}
    for label, sub in sides.items():
        if sub.empty:
            continue
        rows[label] = {
            "TCA": len(sub),
            "% tiros": round(100 * len(sub) / total, 1),
            "eFG%": round(100 * sub["efg"].mean(), 1),
        }
    df = pd.DataFrame(rows).T
    df["TCA"] = df["TCA"].astype(int)
    return df
