
from unittest.mock import MagicMock

import pandas as pd
import pytest

from data_pipeline.clean import clean_vehicles
from data_pipeline import load_postgres as loader


@pytest.fixture
def dataframe():
    vehicles = [
        {
            "bike_id": "test-bike-001",
            "vehicle_type_id": "dott_bicycle",
            "lat": 48.8566,
            "lon": 2.3522,
            "current_fuel_percent": 0.88,
            "current_range_meters": 67562,
            "is_disabled": False,
            "is_reserved": False,
            "last_reported": 1760000000,
        }
    ]

    weather = {
        "current": {
            "temperature_2m": 5.7,
            "relative_humidity_2m": 94,
            "precipitation": 0,
            "wind_speed_10m": 4.3,
            "time": "2026-12-04T10:15",
        }
    }

    return clean_vehicles(vehicles, weather)


def test_sql_value():
    assert loader.sql_value(None) is None
    assert loader.sql_value(float("nan")) is None
    assert loader.sql_value(88) == 88
    assert loader.sql_value("bike-001") == "bike-001"

    value = pd.Series([42]).iloc[0]

    assert loader.sql_value(value) == 42


def test_weather_time():
    result = loader.normalize_weather_time(
        "2026-12-04T10:15"
    )

    assert result.isoformat() == (
        "2026-12-04T09:15:00+00:00"
    )


def test_weather_time_missing():
    assert loader.normalize_weather_time(None) is None


def test_weather_time_ambiguous():
    assert loader.normalize_weather_time(
        "2026-10-25T02:30"
    ) is None


def test_get_connection(monkeypatch):
    mock_connect = MagicMock()

    monkeypatch.setattr(
        loader.psycopg,
        "connect",
        mock_connect,
    )

    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    monkeypatch.setenv("POSTGRES_PORT", "5434")
    monkeypatch.setenv("POSTGRES_DB", "mobility_db")
    monkeypatch.setenv("POSTGRES_USER", "mobility_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")

    loader.get_connection()

    mock_connect.assert_called_once_with(
        host="localhost",
        port=5434,
        dbname="mobility_db",
        user="mobility_user",
        password="test_password",
        connect_timeout=10,
    )


def test_load_postgres(monkeypatch, dataframe):
    connection = MagicMock()
    cursor = MagicMock()

    connection.__enter__.return_value = connection

    connection.cursor.return_value.__enter__.return_value = (
        cursor
    )

    monkeypatch.setattr(
        loader,
        "get_connection",
        lambda: connection,
    )

    result = loader.load_postgres(dataframe)

    assert result == 1

    cursor.executemany.assert_called_once()

    cursor.execute.assert_any_call(
        "DELETE FROM vehicles"
    )

    assert cursor.execute.call_count == 2

    records = cursor.executemany.call_args.args[1]

    assert records[0][0] == "test-bike-001"
    assert records[0][4] == 88


def test_load_empty_dataframe():
    with pytest.raises(ValueError):
        loader.load_postgres(pd.DataFrame())


def test_load_database_error(monkeypatch, dataframe):
    def fail():
        raise ConnectionError("Database unavailable")

    monkeypatch.setattr(
        loader,
        "get_connection",
        fail,
    )

    with pytest.raises(ConnectionError):
        loader.load_postgres(dataframe)
