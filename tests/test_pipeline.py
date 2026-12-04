
import pytest

from data_pipeline.clean import (
    clean_vehicles,
    normalize_boolean,
    normalize_timestamp,
)
from data_pipeline.extract import extract_data
from data_pipeline import pipeline


@pytest.fixture
def vehicle():
    return {
        "bike_id": "bike-001",
        "vehicle_type_id": "dott_bicycle",
        "lat": 48.8566,
        "lon": 2.3522,
        "current_fuel_percent": 0.88,
        "current_range_meters": 67562,
        "is_disabled": False,
        "is_reserved": False,
        "last_reported": 1760000000,
    }


@pytest.fixture
def weather():
    return {
        "current": {
            "temperature_2m": 5.7,
            "relative_humidity_2m": 94,
            "precipitation": 0,
            "wind_speed_10m": 4.3,
            "time": "2026-12-04T10:15",
        }
    }


def test_clean_valid_vehicle(vehicle, weather):
    df = clean_vehicles([vehicle], weather)

    assert len(df) == 1

    row = df.iloc[0]

    assert row["vehicle_id"] == "bike-001"
    assert row["battery_percent"] == 88
    assert row["range_km"] == 67.562
    assert bool(row["is_available"]) is True
    assert row["battery_status"] == "good"
    assert row["temperature"] == 5.7
    assert row["humidity"] == 94


def test_remove_duplicates(vehicle, weather):
    newer = {
        **vehicle,
        "last_reported": 1760000001,
        "current_fuel_percent": 0.5,
    }

    df = clean_vehicles([newer, vehicle], weather)

    assert len(df) == 1
    assert df.iloc[0]["battery_percent"] == 50


def test_invalid_coordinates(vehicle, weather):
    vehicle["lat"] = 200

    df = clean_vehicles([vehicle], weather)

    assert df.empty


def test_missing_id(vehicle, weather):
    vehicle.pop("bike_id")

    assert clean_vehicles([vehicle], weather).empty


def test_empty_id(vehicle, weather):
    vehicle["bike_id"] = " "

    assert clean_vehicles([vehicle], weather).empty


def test_invalid_record(weather):
    assert clean_vehicles([None], weather).empty


def test_missing_battery(vehicle, weather):
    vehicle.pop("current_fuel_percent")

    df = clean_vehicles([vehicle], weather)

    assert df.iloc[0]["battery_status"] == "unknown"


def test_critical_battery(vehicle, weather):
    vehicle["current_fuel_percent"] = 0.15

    df = clean_vehicles([vehicle], weather)

    assert df.iloc[0]["battery_status"] == "critical"


def test_reserved_vehicle(vehicle, weather):
    vehicle["is_reserved"] = True

    df = clean_vehicles([vehicle], weather)

    assert bool(df.iloc[0]["is_available"]) is False


def test_empty_data(weather):
    assert clean_vehicles([], weather).empty


@pytest.mark.parametrize(
    "value, expected",
    [
        (True, True),
        (False, False),
        (1, True),
        (0, False),
        (None, None),
        ("invalid", None),
    ],
)
def test_normalize_boolean(value, expected):
    assert normalize_boolean(value) is expected


def test_normalize_timestamp():
    assert normalize_timestamp(1760000000) is not None
    assert normalize_timestamp(None) is None
    assert normalize_timestamp(-1) is None
    assert normalize_timestamp(1e30) is None


def test_extract_data(monkeypatch, vehicle, weather):
    monkeypatch.setattr(
        "data_pipeline.extract.get_vehicles",
        lambda: [vehicle],
    )

    monkeypatch.setattr(
        "data_pipeline.extract.get_current_weather",
        lambda: weather,
    )

    vehicles, result_weather = extract_data()

    assert len(vehicles) == 1
    assert result_weather == weather


def test_extract_empty_data(monkeypatch):
    monkeypatch.setattr(
        "data_pipeline.extract.get_vehicles",
        lambda: [],
    )

    with pytest.raises(ValueError):
        extract_data()


def test_extract_invalid_weather(monkeypatch, vehicle):
    monkeypatch.setattr(
        "data_pipeline.extract.get_vehicles",
        lambda: [vehicle],
    )

    monkeypatch.setattr(
        "data_pipeline.extract.get_current_weather",
        lambda: {},
    )

    with pytest.raises(ValueError):
        extract_data()


def test_run_pipeline(monkeypatch, tmp_path, vehicle, weather):
    monkeypatch.setattr(
        pipeline,
        "extract_data",
        lambda: ([vehicle], weather),
    )

    monkeypatch.setattr(
        pipeline,
        "OUTPUT_DIR",
        tmp_path,
    )

    df = pipeline.run_pipeline()

    assert len(df) == 1
    assert (tmp_path / "vehicles.csv").exists()


def test_run_pipeline_empty(monkeypatch, weather):
    monkeypatch.setattr(
        pipeline,
        "extract_data",
        lambda: ([], weather),
    )

    with pytest.raises(ValueError):
        pipeline.run_pipeline()


def test_main_success(monkeypatch):
    monkeypatch.setattr("sys.argv", ["pipeline"])
    monkeypatch.setattr(pipeline, "run_pipeline", lambda: None)

    assert pipeline.main() == 0


def test_main_failure(monkeypatch):
    def fail():
        raise ValueError("Erreur simulée")

    monkeypatch.setattr("sys.argv", ["pipeline"])
    monkeypatch.setattr(pipeline, "run_pipeline", fail)

    assert pipeline.main() == 1



def test_pipeline_with_postgres(
    monkeypatch,
    tmp_path,
    vehicle,
    weather,
):
    monkeypatch.setattr(
        pipeline,
        "extract_data",
        lambda: ([vehicle], weather),
    )

    monkeypatch.setattr(
        pipeline,
        "OUTPUT_DIR",
        tmp_path,
    )

    loaded = []

    def fake_load(df):
        loaded.append(len(df))

    monkeypatch.setattr(
        pipeline,
        "load_postgres",
        fake_load,
    )

    result = pipeline.run_pipeline(
        store_postgres=True
    )

    assert len(result) == 1
    assert loaded == [1]
    
    

def test_pipeline_with_both_databases(
    monkeypatch,
    tmp_path,
    vehicle,
    weather,
):
    monkeypatch.setattr(
        pipeline,
        "extract_data",
        lambda: ([vehicle], weather),
    )

    monkeypatch.setattr(
        pipeline,
        "OUTPUT_DIR",
        tmp_path,
    )

    loaded = []

    monkeypatch.setattr(
        pipeline,
        "load_postgres",
        lambda df: loaded.append("postgres"),
    )

    monkeypatch.setattr(
        pipeline,
        "load_cassandra",
        lambda df: loaded.append("cassandra"),
    )

    result = pipeline.run_pipeline(
        store_postgres=True,
        store_cassandra=True,
    )

    assert len(result) == 1

    assert loaded == [
        "postgres",
        "cassandra",
    ]


