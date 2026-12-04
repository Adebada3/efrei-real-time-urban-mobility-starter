
"""Dashboard Real-Time Urban Mobility Intelligence."""

import pandas as pd
import streamlit as st

from frontend.api_client import (
    APIError,
    get_api_url,
    get_health,
    get_kpis,
    get_weather,
    get_vehicles,
    get_history,
    get_vehicle_history,
)

from frontend.visualizations import (
    vehicle_map,
    battery_distribution,
    range_distribution,
    battery_status_chart,
    availability_chart,
    history_chart,
)


st.set_page_config(
    page_title="Urban Mobility Intelligence",
    page_icon="🚲",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(ttl=30, show_spinner=False)
def load_current_data():
    return (
        get_kpis(),
        get_weather(),
        get_vehicles(),
    )


@st.cache_data(ttl=60, show_spinner=False)
def load_history(days):
    return get_history(days)


@st.cache_data(ttl=60, show_spinner=False)
def load_vehicle_history(vehicle_id, days):
    return get_vehicle_history(vehicle_id, days)


def format_value(value, suffix=""):
    if value is None or pd.isna(value):
        return "N/A"

    return f"{value:.2f}{suffix}"


st.title("🚲 Real-Time Urban Mobility Intelligence")

st.caption(
    "Paris | Dott GBFS & Open-Meteo | "
    "EFREI — M2 Data Engineering"
)

with st.sidebar:
    st.header("Configuration")

    st.caption(f"API : {get_api_url()}")

    if st.button(
        "🔄 Actualiser les données",
        use_container_width=True,
    ):
        st.cache_data.clear()

    auto_refresh = st.toggle(
        "Actualisation automatique",
        value=True,
    )

    refresh_interval = st.selectbox(
        "Intervalle d'actualisation",
        [30, 60, 120, 300],
        index=1,
        format_func=lambda value: f"{value} secondes",
    )

    st.divider()

    st.header("Filtres")

    battery_limits = st.slider(
        "Batterie (%)",
        min_value=0,
        max_value=100,
        value=(0, 100),
    )

    range_limits = st.slider(
        "Autonomie (km)",
        min_value=0,
        max_value=200,
        value=(0, 200),
    )

    availability = st.selectbox(
        "Disponibilité",
        [
            "Tous",
            "Disponibles",
            "Indisponibles",
            "Inconnue",
        ],
    )

    vehicle_type = st.text_input(
        "Type de véhicule",
        placeholder="Ex. dott_bicycle",
    )

    include_unknown = st.checkbox(
        "Inclure les batteries et autonomies inconnues",
        value=True,
    )

    days = st.selectbox(
        "Période historique",
        [1, 3, 7, 14, 30],
        format_func=lambda value: f"{value} jour(s)",
    )

    st.divider()

    st.caption("Projet CI/CD — EFREI")


@st.fragment(
    run_every=(
        refresh_interval
        if auto_refresh
        else None
    )
)
def render_dashboard():

    try:
        health = get_health()

        if health.get("status") == "healthy":
            st.success(
                "API, PostgreSQL et Cassandra opérationnels"
            )
        else:
            st.warning("Certains services sont dégradés.")

    except APIError:
        st.warning(
            "Healthcheck indisponible ou services dégradés."
        )

    try:
        kpis, weather, vehicles = load_current_data()

    except APIError as exc:
        st.error(str(exc))
        return

    st.caption(
        "Dernière ingestion : "
        f"{kpis.get('last_update') or 'Inconnue'}"
    )

    st.subheader("Indicateurs globaux")

    cols = st.columns(4)

    cols[0].metric(
        "Véhicules recensés",
        kpis["total_vehicles"],
    )

    cols[1].metric(
        "Disponibles",
        kpis["available_vehicles"],
    )

    cols[2].metric(
        "Batterie moyenne",
        format_value(
            kpis["average_battery"], " %"
        ),
    )

    cols[3].metric(
        "Batteries critiques",
        kpis["critical_vehicles"],
    )

    cols = st.columns(4)

    cols[0].metric(
        "Autonomie moyenne",
        format_value(
            kpis["average_range_km"], " km"
        ),
    )

    cols[1].metric(
        "Disponibilité estimée",
        format_value(
            kpis["availability_rate"], " %"
        ),
    )

    cols[2].metric(
        "Désactivés",
        kpis["disabled_vehicles"],
    )

    cols[3].metric(
        "Réservés",
        kpis["reserved_vehicles"],
    )

    st.divider()

    st.subheader("🌤️ Conditions météorologiques")

    cols = st.columns(4)

    cols[0].metric(
        "Température",
        format_value(
            weather.get("temperature"), " °C"
        ),
    )

    cols[1].metric(
        "Humidité",
        format_value(
            weather.get("humidity"), " %"
        ),
    )

    cols[2].metric(
        "Précipitations",
        format_value(
            weather.get("precipitation"), " mm"
        ),
    )

    cols[3].metric(
        "Vent",
        format_value(
            weather.get("wind_speed"), " km/h"
        ),
    )

    st.divider()

    df = pd.DataFrame(vehicles)

    if df.empty:
        st.warning("Aucun véhicule disponible.")
        return

    df["battery_percent"] = pd.to_numeric(
        df["battery_percent"],
        errors="coerce",
    )

    df["range_km"] = pd.to_numeric(
        df["range_km"],
        errors="coerce",
    )

    filtered = df.copy()

    battery_mask = filtered[
        "battery_percent"
    ].between(*battery_limits)

    range_mask = filtered[
        "range_km"
    ].between(*range_limits)

    if include_unknown:
        battery_mask |= filtered[
            "battery_percent"
        ].isna()

        range_mask |= filtered[
            "range_km"
        ].isna()

    filtered = filtered[
        battery_mask & range_mask
    ]

    if availability == "Disponibles":
        filtered = filtered[
            filtered["is_available"].eq(True)
        ]

    elif availability == "Indisponibles":
        filtered = filtered[
            filtered["is_available"].eq(False)
        ]

    elif availability == "Inconnue":
        filtered = filtered[
            filtered["is_available"].isna()
        ]

    if vehicle_type.strip():
        filtered = filtered[
            filtered["vehicle_type"].str.contains(
                vehicle_type.strip(),
                case=False,
                regex=False,
                na=False,
            )
        ]

    st.subheader("Exploration des véhicules")

    st.info(
        f"{len(filtered)} véhicules correspondent "
        f"aux filtres sur {len(df)} véhicules chargés."
    )

    if len(df) >= 10000:
        st.warning(
            "La limite de 10 000 véhicules de "
            "l'API est atteinte."
        )

    tab_map, tab_charts, tab_data, tab_history = st.tabs([
        "🗺️ Carte",
        "📊 Analyses",
        "📋 Données",
        "📈 Historique",
    ])

    with tab_map:

        if filtered.empty:
            st.warning("Aucun véhicule pour ces filtres.")

        else:
            st.pydeck_chart(
                vehicle_map(filtered),
                use_container_width=True,
            )

            st.markdown(
                "🔴 Critique : moins de 20 % | "
                "🟠 Faible : 20 à moins de 40 % | "
                "🟢 Bonne : 40 % et plus | "
                "⚪ Inconnue"
            )

    with tab_charts:

        if filtered.empty:
            st.warning("Aucune donnée à représenter.")

        else:
            left, right = st.columns(2)

            with left:
                st.plotly_chart(
                    battery_distribution(filtered),
                    use_container_width=True,
                )

                st.plotly_chart(
                    battery_status_chart(filtered),
                    use_container_width=True,
                )

            with right:
                st.plotly_chart(
                    range_distribution(filtered),
                    use_container_width=True,
                )

                st.plotly_chart(
                    availability_chart(filtered),
                    use_container_width=True,
                )

    with tab_data:

        st.dataframe(
            filtered,
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Télécharger les données filtrées",
            data=filtered.to_csv(index=False),
            file_name="mobility_vehicles.csv",
            mime="text/csv",
        )

    with tab_history:

        st.caption(
            "Historique global Cassandra. "
            "La période sélectionnée s'applique "
            "aux graphiques historiques."
        )

        try:
            history = pd.DataFrame(
                load_history(days)
            )

            if history.empty:
                st.info(
                    "Aucune observation historique "
                    "pour cette période."
                )

            else:
                st.plotly_chart(
                    history_chart(
                        history,
                        "average_battery",
                        "Évolution de la batterie moyenne",
                        "Batterie (%)",
                    ),
                    use_container_width=True,
                )

                st.plotly_chart(
                    history_chart(
                        history,
                        "critical_vehicles",
                        "Évolution des batteries critiques",
                        "Véhicules critiques",
                    ),
                    use_container_width=True,
                )

                st.plotly_chart(
                    history_chart(
                        history,
                        "total_vehicles",
                        "Évolution du nombre de véhicules",
                        "Nombre de véhicules",
                    ),
                    use_container_width=True,
                )

        except APIError as exc:
            st.warning(str(exc))

        st.subheader("Historique individuel")

        vehicle_id = st.selectbox(
            "Sélectionner un véhicule",
            options=filtered[
                "vehicle_id"
            ].tolist(),
            index=None,
            placeholder="Choisir un identifiant",
        )

        if vehicle_id:

            try:
                individual = pd.DataFrame(
                    load_vehicle_history(
                        vehicle_id,
                        days,
                    )
                )

                if individual.empty:
                    st.info(
                        "Aucun historique pour ce véhicule."
                    )

                else:
                    st.plotly_chart(
                        history_chart(
                            individual,
                            "battery_percent",
                            "Évolution de la batterie",
                            "Batterie (%)",
                        ),
                        use_container_width=True,
                    )

                    st.dataframe(
                        individual,
                        use_container_width=True,
                        hide_index=True,
                    )

            except APIError as exc:
                st.warning(str(exc))

    st.divider()

    st.caption(
        "Sources : Dott GBFS et Open-Meteo | "
        "FastAPI · PostgreSQL · Cassandra · Streamlit"
    )


render_dashboard()
