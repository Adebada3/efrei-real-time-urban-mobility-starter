
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pandas as pd
import pytest

from cassandra import ConsistencyLevel

from data_pipeline import load_cassandra as loader


@pytest.fixture
def dataframe():
    return pd.DataFrame([
        {
            "vehicle_id": "bike-001",
            "vehicle_type": "dott_bicycle",
            "latitude": 48.8566,
            "longitude": 2.3522,
            "battery_percent": 15.0,
            "range_km": 10.0,
            "battery_status": "critical",
            "is_disabled": False,
            "is_reserved": False,
            "is_available": True,
            "last_reported": pd.Timestamp(
                "2026-12-04T10:00:00Z"
            ),
            "ingested_at": pd.Timestamp(
                "2026-12-04T10:05:00Z"
            ),
            "temperature": 6.5,
            "humidity": 92,
            "precipitation": 0.0,
            "wind_speed": 2.2,
        }
    ])


def test_to_utc_datetime():
    result = loader.to_utc_datetime(
        "2026-12-04T10:00:00Z"
    )

    assert result == datetime(
        2026, 12, 4, 10, 0,
        tzinfo=timezone.utc,
    )


def test_naive_datetime():
    result = loader.to_utc_datetime(
        "2026-12-04T10:00:00"
    )

    assert result.tzinfo == timezone.utc


def test_missing_datetime():
    assert loader.to_utc_datetime(None) is None


def test_build_vehicle_records(dataframe):
    timestamp = loader.to_utc_datetime(
        dataframe.iloc[0]["ingested_at"]
    )

    records = loader.build_vehicle_records(
        dataframe, timestamp
    )

    assert len(records) == 1
    assert len(records[0]) == 13
    assert records[0][0] == "bike-001"
    assert records[0][1] == timestamp.date()
    assert records[0][6] == 15.0


def test_build_mobility_record(dataframe):
    timestamp = loader.to_utc_datetime(
        dataframe.iloc[0]["ingested_at"]
    )

    record = loader.build_mobility_record(
        dataframe, timestamp
    )

    assert len(record) == 15
    assert record[2] == 1
    assert record[3] == 1
    assert record[6] == 1
    assert record[8] == 15.0
    assert record[9] == 10.0
    assert record[10] == 100.0


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1", "cassandra1,cassandra2"],
)
def test_get_cluster(monkeypatch, host):
    mock_cluster = MagicMock()

    monkeypatch.setattr(
        loader, "Cluster", mock_cluster
    )

    monkeypatch.setenv(
        "CASSANDRA_HOST", host
    )

    monkeypatch.setenv(
        "CASSANDRA_PORT", "9042"
    )

    monkeypatch.setenv(
        "CASSANDRA_DATACENTER", "datacenter1"
    )

    loader.get_cluster()

    assert mock_cluster.call_args.kwargs[
        "contact_points"
    ] == host.split(",")

    assert mock_cluster.call_args.kwargs[
        "port"
    ] == 9042


def test_load_cassandra(monkeypatch, dataframe):
    cluster = MagicMock()
    session = cluster.connect.return_value

    vehicle_statement = MagicMock()
    mobility_statement = MagicMock()

    session.prepare.side_effect = [
        vehicle_statement,
        mobility_statement,
    ]

    execute_concurrent = MagicMock()

    monkeypatch.setattr(
        loader, "get_cluster", lambda: cluster
    )

    monkeypatch.setattr(
        loader,
        "execute_concurrent_with_args",
        execute_concurrent,
    )

    result = loader.load_cassandra(dataframe)

    assert result == 1

    assert vehicle_statement.consistency_level == (
        ConsistencyLevel.QUORUM
    )

    assert mobility_statement.consistency_level == (
        ConsistencyLevel.QUORUM
    )

    execute_concurrent.assert_called_once()

    session.execute.assert_called_once()

    cluster.shutdown.assert_called_once()


def test_empty_dataframe():
    with pytest.raises(ValueError):
        loader.load_cassandra(pd.DataFrame())


def test_cassandra_error(monkeypatch, dataframe):
    cluster = MagicMock()

    cluster.connect.side_effect = ConnectionError(
        "Cassandra unavailable"
    )

    monkeypatch.setattr(
        loader, "get_cluster", lambda: cluster
    )

    with pytest.raises(ConnectionError):
        loader.load_cassandra(dataframe)

    cluster.shutdown.assert_called_once()
