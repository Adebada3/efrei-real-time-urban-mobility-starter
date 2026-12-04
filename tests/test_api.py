
"""Tests automatisés de l'API REST."""

from collections import namedtuple
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)

NOW = datetime.now(timezone.utc)


@pytest.fixture
def vehicle():
    return {
        "vehicle_id": "bike-001",
        "vehicle_type": "dott_bicycle",
        "latitude": 48.8566,
        "longitude": 2.3522,
        "battery_percent": 15.0,
        "range_km": 8.5,
        "is_disabled": False,
        "is_reserved": False,
        "is_available": True,
        "battery_status": "critical",
        "last_reported": NOW,
        "ingested_at": NOW,
    }


@pytest.fixture
def kpis():
    return {
        "total_vehicles": 100,
        "available_vehicles": 90,
        "disabled_vehicles": 5,
        "reserved_vehicles": 5,
        "critical_vehicles": 20,
        "unknown_battery_vehicles": 0,
        "average_battery": 55.0,
        "average_range_km": 35.0,
        "availability_rate": 90.0,
        "last_update": NOW,
    }


@pytest.fixture
def postgres_mock(monkeypatch):
    context = MagicMock()
    cursor = context.__enter__.return_value

    for module in ("health", "vehicles", "analytics"):
        monkeypatch.setattr(
            f"backend.routers.{module}.postgres_cursor",
            lambda: context,
        )

    return context, cursor


@pytest.fixture
def cassandra_mock(monkeypatch):
    context = MagicMock()
    session = context.__enter__.return_value

    for module in ("health", "history"):
        monkeypatch.setattr(
            f"backend.routers.{module}.cassandra_session",
            lambda: context,
        )

    return context, session


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_swagger():
    response = client.get("/docs")
    assert response.status_code == 200
    assert "Swagger UI" in response.text


def test_redoc():
    assert client.get("/redoc").status_code == 200


def test_openapi():
    response = client.get("/openapi.json")
    assert response.status_code == 200

    paths = response.json()["paths"]

    for path in (
        "/health",
        "/vehicles",
        "/vehicles/critical",
        "/vehicles/{vehicle_id}",
        "/kpis",
        "/weather",
        "/history",
        "/vehicles/{vehicle_id}/history",
    ):
        assert path in paths


def test_health_success(postgres_mock, cassandra_mock):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["services"] == {
        "api": "up",
        "postgres": "up",
        "cassandra": "up",
    }


def test_health_postgres_failure(
    postgres_mock, cassandra_mock
):
    context, _ = postgres_mock
    context.__enter__.side_effect = ConnectionError()

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["services"]["postgres"] == "down"


def test_health_cassandra_failure(
    postgres_mock, cassandra_mock
):
    context, _ = cassandra_mock
    context.__enter__.side_effect = ConnectionError()

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["services"]["cassandra"] == "down"


def test_unknown_endpoint():
    assert client.get("/unknown").status_code == 404


def test_vehicles(postgres_mock, vehicle):
    _, cursor = postgres_mock
    cursor.fetchall.return_value = [vehicle]

    response = client.get("/vehicles")

    assert response.status_code == 200
    assert response.json()[0]["vehicle_id"] == "bike-001"


def test_vehicle_filters(postgres_mock, vehicle):
    _, cursor = postgres_mock
    cursor.fetchall.return_value = [vehicle]

    response = client.get(
        "/vehicles?battery_min=0&battery_max=20"
        "&range_min=5&range_max=10"
        "&available=true&vehicle_type=dott_bicycle"
        "&battery_status=critical&limit=5&offset=0"
    )

    assert response.status_code == 200

    query, params = cursor.execute.call_args.args

    assert "battery_percent >= %s" in query
    assert "battery_percent <= %s" in query
    assert "is_available = %s" in query
    assert "vehicle_type = %s" in query
    assert params == [
        0.0, 20.0, 5.0, 10.0, True,
        "dott_bicycle", "critical", 5, 0,
    ]


def test_available_false(postgres_mock):
    _, cursor = postgres_mock
    cursor.fetchall.return_value = []

    response = client.get("/vehicles?available=false")

    assert response.status_code == 200
    assert cursor.execute.call_args.args[1][0] is False


@pytest.mark.parametrize(
    "query",
    [
        "battery_max=101",
        "battery_min=-1",
        "range_min=-5",
        "limit=0",
        "offset=-1",
        "battery_status=invalid",
        "battery_min=80&battery_max=20",
        "range_min=50&range_max=10",
    ],
)
def test_invalid_filters(query):
    response = client.get(f"/vehicles?{query}")
    assert response.status_code == 422


def test_critical_vehicles(postgres_mock, vehicle):
    _, cursor = postgres_mock
    cursor.fetchall.return_value = [vehicle]

    response = client.get("/vehicles/critical")

    assert response.status_code == 200
    assert response.json()[0]["battery_percent"] == 15
    assert "battery_percent < 20" in (
        cursor.execute.call_args.args[0]
    )


def test_vehicle_details(postgres_mock, vehicle):
    _, cursor = postgres_mock
    cursor.fetchone.return_value = vehicle

    response = client.get("/vehicles/bike-001")

    assert response.status_code == 200
    assert response.json()["vehicle_id"] == "bike-001"


def test_vehicle_not_found(postgres_mock):
    _, cursor = postgres_mock
    cursor.fetchone.return_value = None

    response = client.get("/vehicles/unknown")

    assert response.status_code == 404


def test_kpis(postgres_mock, kpis):
    _, cursor = postgres_mock
    cursor.fetchone.return_value = kpis

    response = client.get("/kpis")

    assert response.status_code == 200
    assert response.json()["total_vehicles"] == 100
    assert response.json()["average_battery"] == 55


def test_weather(postgres_mock):
    _, cursor = postgres_mock

    cursor.fetchone.return_value = {
        "temperature": 6.5,
        "humidity": 92,
        "precipitation": 0,
        "wind_speed": 2.2,
        "weather_time": NOW,
        "ingested_at": NOW,
    }

    response = client.get("/weather")

    assert response.status_code == 200
    assert response.json()["temperature"] == 6.5


@pytest.mark.parametrize("path", ["/kpis", "/weather"])
def test_analytics_not_found(postgres_mock, path):
    _, cursor = postgres_mock
    cursor.fetchone.return_value = None

    assert client.get(path).status_code == 404


@pytest.mark.parametrize(
    "path",
    [
        "/vehicles",
        "/vehicles/critical",
        "/vehicles/bike-001",
        "/kpis",
        "/weather",
    ],
)
def test_postgres_unavailable(postgres_mock, path):
    context, _ = postgres_mock
    context.__enter__.side_effect = ConnectionError()

    assert client.get(path).status_code == 503


def make_row(values):
    row_type = namedtuple("CassandraRow", values.keys())
    return row_type(**values)


def test_history(cassandra_mock, kpis):
    _, session = cassandra_mock

    values = {
        key: value
        for key, value in kpis.items()
        if key != "last_update"
    }

    values["snapshot_date"] = NOW.date()
    values["ingested_at"] = NOW.replace(tzinfo=None)

    session.execute.return_value = [make_row(values)]

    response = client.get("/history?days=1")

    assert response.status_code == 200
    assert response.json()[0]["total_vehicles"] == 100


def test_vehicle_history(cassandra_mock, vehicle):
    _, session = cassandra_mock

    values = {
        **vehicle,
        "snapshot_date": NOW.date(),
    }

    session.execute.return_value = [make_row(values)]

    response = client.get("/vehicles/bike-001/history")

    assert response.status_code == 200
    assert response.json()[0]["vehicle_id"] == "bike-001"


@pytest.mark.parametrize(
    "path",
    ["/history", "/vehicles/bike-001/history"],
)
def test_empty_history(cassandra_mock, path):
    _, session = cassandra_mock
    session.execute.return_value = []

    response = client.get(path)

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "path",
    ["/history", "/vehicles/bike-001/history"],
)
def test_history_unavailable(cassandra_mock, path):
    context, _ = cassandra_mock
    context.__enter__.side_effect = ConnectionError()

    assert client.get(path).status_code == 503


@pytest.mark.parametrize(
    "path",
    ["/history", "/vehicles/bike-001/history"],
)
def test_history_invalid_days(path):
    assert client.get(f"{path}?days=31").status_code == 422
