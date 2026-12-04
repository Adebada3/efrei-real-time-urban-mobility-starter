
"""Tests fonctionnels du dashboard Streamlit."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from frontend import api_client


ROOT_DIR = Path(__file__).resolve().parents[1]
APP_FILE = ROOT_DIR / "frontend" / "app.py"

NOW = "2026-12-04T12:00:00Z"


@pytest.fixture
def mock_api(monkeypatch):

    vehicles = [
        {
            "vehicle_id": "bike-001",
            "vehicle_type": "dott_bicycle",
            "latitude": 48.8566,
            "longitude": 2.3522,
            "battery_percent": 15.0,
            "range_km": 5.0,
            "battery_status": "critical",
            "is_available": True,
            "is_disabled": False,
            "is_reserved": False,
            "last_reported": NOW,
            "ingested_at": NOW,
        },
        {
            "vehicle_id": "bike-002",
            "vehicle_type": "dott_bicycle",
            "latitude": 48.86,
            "longitude": 2.36,
            "battery_percent": 75.0,
            "range_km": 50.0,
            "battery_status": "good",
            "is_available": False,
            "is_disabled": True,
            "is_reserved": False,
            "last_reported": NOW,
            "ingested_at": NOW,
        },
        {
            "vehicle_id": "bike-003",
            "vehicle_type": "dott_scooter",
            "latitude": 48.87,
            "longitude": 2.37,
            "battery_percent": None,
            "range_km": None,
            "battery_status": "unknown",
            "is_available": None,
            "is_disabled": None,
            "is_reserved": None,
            "last_reported": NOW,
            "ingested_at": NOW,
        },
    ]

    kpis = {
        "total_vehicles": 3,
        "available_vehicles": 1,
        "disabled_vehicles": 1,
        "reserved_vehicles": 0,
        "critical_vehicles": 1,
        "unknown_battery_vehicles": 1,
        "average_battery": 45.0,
        "average_range_km": 27.5,
        "availability_rate": 33.33,
        "last_update": NOW,
    }

    weather = {
        "temperature": 6.5,
        "humidity": 90,
        "precipitation": 0,
        "wind_speed": 5.2,
        "weather_time": NOW,
        "ingested_at": NOW,
    }

    history = [
        {
            "ingested_at": "2026-12-04T11:55:00Z",
            "average_battery": 46.0,
            "critical_vehicles": 1,
            "total_vehicles": 3,
        },
        {
            "ingested_at": NOW,
            "average_battery": 45.0,
            "critical_vehicles": 1,
            "total_vehicles": 3,
        },
    ]

    individual_history = [
        {
            **vehicles[0],
            "ingested_at": "2026-12-04T11:55:00Z",
            "battery_percent": 18.0,
        },
        vehicles[0],
    ]

    responses = {
        "get_health": {
            "status": "healthy",
            "services": {
                "api": "up",
                "postgres": "up",
                "cassandra": "up",
            },
        },
        "get_kpis": kpis,
        "get_weather": weather,
        "get_vehicles": vehicles,
        "get_history": history,
        "get_vehicle_history": individual_history,
    }

    mocks = {}

    for name, response in responses.items():
        mock = Mock(return_value=response)

        monkeypatch.setattr(
            api_client,
            name,
            mock,
        )

        mocks[name] = mock

    return mocks


def launch_app():
    """Démarre une session de test Streamlit."""

    import streamlit as st

    st.cache_data.clear()

    app = AppTest.from_file(
        str(APP_FILE),
        default_timeout=30,
    )

    return app.run()


def find_widget(widgets, label):
    """Recherche un widget par son libellé."""

    return next(
        widget
        for widget in widgets
        if widget.label == label
    )


def test_dashboard_loads(mock_api):
    app = launch_app()

    assert len(app.exception) == 0
    assert len(app.title) > 0
    assert "Urban Mobility Intelligence" in app.title[0].value
    assert len(app.metric) == 12


def test_dashboard_kpis(mock_api):
    app = launch_app()

    metrics = {
        metric.label: metric.value
        for metric in app.metric
    }

    assert metrics["Véhicules recensés"] == "3"
    assert metrics["Disponibles"] == "1"
    assert metrics["Batteries critiques"] == "1"
    assert metrics["Batterie moyenne"] == "45.00 %"


def test_dashboard_health(mock_api):
    app = launch_app()

    assert len(app.exception) == 0

    assert any(
        "opérationnels" in item.value
        for item in app.success
    )


def test_battery_filter(mock_api):
    app = launch_app()

    find_widget(
        app.slider,
        "Batterie (%)",
    ).set_value((0, 19))

    find_widget(
        app.checkbox,
        "Inclure les batteries et autonomies inconnues",
    ).uncheck()

    app.run()

    assert len(app.exception) == 0

    assert any(
        "1 véhicules correspondent" in item.value
        for item in app.info
    )


@pytest.mark.parametrize(
    "availability",
    [
        "Disponibles",
        "Indisponibles",
        "Inconnue",
    ],
)
def test_availability_filter(mock_api, availability):
    app = launch_app()

    find_widget(
        app.selectbox,
        "Disponibilité",
    ).select(availability)

    app.run()

    assert len(app.exception) == 0

    assert any(
        "1 véhicules correspondent" in item.value
        for item in app.info
    )


def test_vehicle_type_filter(mock_api):
    app = launch_app()

    find_widget(
        app.text_input,
        "Type de véhicule",
    ).set_value("dott_bicycle")

    app.run()

    assert len(app.exception) == 0

    assert any(
        "2 véhicules correspondent" in item.value
        for item in app.info
    )


def test_no_matching_vehicle(mock_api):
    app = launch_app()

    find_widget(
        app.text_input,
        "Type de véhicule",
    ).set_value("unknown-type")

    app.run()

    assert len(app.exception) == 0

    assert any(
        "Aucun véhicule pour ces filtres" in item.value
        for item in app.warning
    )


def test_empty_vehicles(mock_api):
    mock_api["get_vehicles"].return_value = []

    app = launch_app()

    assert len(app.exception) == 0

    assert any(
        "Aucun véhicule disponible" in item.value
        for item in app.warning
    )


def test_missing_kpi_values(mock_api):
    mock_api["get_kpis"].return_value[
        "average_battery"
    ] = None

    app = launch_app()

    assert len(app.exception) == 0

    metrics = {
        metric.label: metric.value
        for metric in app.metric
    }

    assert metrics["Batterie moyenne"] == "N/A"


def test_api_unavailable(mock_api):
    mock_api["get_kpis"].side_effect = (
        api_client.APIError("API indisponible")
    )

    app = launch_app()

    assert len(app.exception) == 0

    assert any(
        "API indisponible" in item.value
        for item in app.error
    )


def test_degraded_health(mock_api):
    mock_api["get_health"].return_value = {
        "status": "degraded"
    }

    app = launch_app()

    assert len(app.exception) == 0

    assert any(
        "services sont dégradés" in item.value
        for item in app.warning
    )


def test_health_unavailable(mock_api):
    mock_api["get_health"].side_effect = (
        api_client.APIError("Health indisponible")
    )

    app = launch_app()

    assert len(app.exception) == 0

    assert any(
        "Healthcheck indisponible" in item.value
        for item in app.warning
    )


def test_empty_history(mock_api):
    mock_api["get_history"].return_value = []

    app = launch_app()

    assert len(app.exception) == 0

    assert any(
        "Aucune observation historique" in item.value
        for item in app.info
    )


def test_history_unavailable(mock_api):
    mock_api["get_history"].side_effect = (
        api_client.APIError("Historique indisponible")
    )

    app = launch_app()

    assert len(app.exception) == 0

    assert any(
        "Historique indisponible" in item.value
        for item in app.warning
    )


def test_individual_history(mock_api):
    app = launch_app()

    find_widget(
        app.selectbox,
        "Sélectionner un véhicule",
    ).select("bike-001")

    app.run()

    assert len(app.exception) == 0

    mock_api["get_vehicle_history"].assert_called_with(
        "bike-001", 1
    )


def test_empty_individual_history(mock_api):
    mock_api["get_vehicle_history"].return_value = []

    app = launch_app()

    find_widget(
        app.selectbox,
        "Sélectionner un véhicule",
    ).select("bike-001")

    app.run()

    assert len(app.exception) == 0

    assert any(
        "Aucun historique pour ce véhicule" in item.value
        for item in app.info
    )


def test_individual_history_unavailable(mock_api):
    mock_api["get_vehicle_history"].side_effect = (
        api_client.APIError("Historique individuel indisponible")
    )

    app = launch_app()

    find_widget(
        app.selectbox,
        "Sélectionner un véhicule",
    ).select("bike-001")

    app.run()

    assert len(app.exception) == 0

    assert any(
        "Historique individuel indisponible" in item.value
        for item in app.warning
    )


def test_history_period(mock_api):
    app = launch_app()

    find_widget(
        app.selectbox,
        "Période historique",
    ).select(7)

    app.run()

    assert len(app.exception) == 0

    mock_api["get_history"].assert_called_with(7)


def test_manual_refresh(mock_api):
    app = launch_app()

    initial_calls = mock_api["get_kpis"].call_count

    app.button[0].click().run()

    assert len(app.exception) == 0

    assert (
        mock_api["get_kpis"].call_count
        > initial_calls
    )


def test_disable_auto_refresh(mock_api):
    app = launch_app()

    find_widget(
        app.toggle,
        "Actualisation automatique",
    ).set_value(False)

    app.run()

    assert len(app.exception) == 0
    assert app.toggle[0].value is False
