
"""Visualisations du dashboard de mobilité urbaine."""

import pandas as pd
import plotly.express as px
import pydeck as pdk


BATTERY_COLORS = {
    "critical": [220, 38, 38, 210],
    "low": [245, 158, 11, 210],
    "good": [22, 163, 74, 210],
    "unknown": [148, 163, 184, 180],
}

CHART_COLORS = {
    "Critique": "#dc2626",
    "Faible": "#f59e0b",
    "Bonne": "#16a34a",
    "Inconnue": "#94a3b8",
}

BATTERY_LABELS = {
    "critical": "Critique",
    "low": "Faible",
    "good": "Bonne",
    "unknown": "Inconnue",
}


def vehicle_map(df):
    """Construit une carte interactive des véhicules."""

    data = df.copy()

    data = data.dropna(
        subset=["latitude", "longitude"]
    )

    data["color"] = data["battery_status"].map(
        lambda status: BATTERY_COLORS.get(
            status,
            BATTERY_COLORS["unknown"],
        )
    )

    data["battery_display"] = data[
        "battery_percent"
    ].map(
        lambda value: (
            f"{value:.1f} %"
            if pd.notna(value)
            else "Inconnue"
        )
    )

    data["range_display"] = data["range_km"].map(
        lambda value: (
            f"{value:.2f} km"
            if pd.notna(value)
            else "Inconnue"
        )
    )

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=data,
        get_position="[longitude, latitude]",
        get_fill_color="color",
        get_radius=35,
        radius_min_pixels=3,
        radius_max_pixels=12,
        pickable=True,
        auto_highlight=True,
    )

    view = pdk.ViewState(
        latitude=48.8566,
        longitude=2.3522,
        zoom=11,
        pitch=0,
    )

    return pdk.Deck(
        layers=[layer],
        initial_view_state=view,
        map_style=(
            "https://basemaps.cartocdn.com/"
            "gl/positron-gl-style/style.json"
        ),
        tooltip={
            "text": (
                "Véhicule : {vehicle_id}\n"
                "Type : {vehicle_type}\n"
                "Batterie : {battery_display}\n"
                "Autonomie : {range_display}\n"
                "Disponible : {is_available}"
            ),
        },
    )


def battery_distribution(df):
    """Distribution des niveaux de batterie."""

    return px.histogram(
        df,
        x="battery_percent",
        nbins=20,
        title="Distribution des batteries",
        labels={
            "battery_percent": "Batterie (%)",
            "count": "Nombre de véhicules",
        },
        color_discrete_sequence=["#0d9488"],
    )


def range_distribution(df):
    """Distribution des autonomies."""

    return px.histogram(
        df,
        x="range_km",
        nbins=20,
        title="Distribution des autonomies",
        labels={
            "range_km": "Autonomie (km)",
            "count": "Nombre de véhicules",
        },
        color_discrete_sequence=["#2563eb"],
    )


def battery_status_chart(df):
    """Répartition des catégories de batterie."""

    data = (
        df["battery_status"]
        .map(BATTERY_LABELS)
        .fillna("Inconnue")
        .value_counts()
        .rename_axis("status")
        .reset_index(name="count")
    )

    return px.pie(
        data,
        names="status",
        values="count",
        hole=0.5,
        color="status",
        color_discrete_map=CHART_COLORS,
        title="Répartition des niveaux de batterie",
    )


def availability_chart(df):
    """Répartition de la disponibilité estimée."""

    labels = df["is_available"].map({
        True: "Disponible",
        False: "Indisponible",
    }).fillna("Inconnue")

    data = (
        labels.value_counts()
        .rename_axis("status")
        .reset_index(name="count")
    )

    return px.bar(
        data,
        x="status",
        y="count",
        color="status",
        color_discrete_map={
            "Disponible": "#16a34a",
            "Indisponible": "#dc2626",
            "Inconnue": "#94a3b8",
        },
        title="Disponibilité des véhicules",
        labels={
            "status": "Statut",
            "count": "Nombre de véhicules",
        },
    )


def history_chart(df, column, title, label):
    """Construit une courbe historique."""

    data = df.copy()

    data["ingested_at"] = pd.to_datetime(
        data["ingested_at"],
        utc=True,
        errors="coerce",
    )

    data = data.sort_values("ingested_at")

    return px.line(
        data,
        x="ingested_at",
        y=column,
        markers=True,
        title=title,
        labels={
            "ingested_at": "Date de collecte (UTC)",
            column: label,
        },
        color_discrete_sequence=["#0d9488"],
    )
