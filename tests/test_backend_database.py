
"""Tests des gestionnaires de connexion."""

from unittest.mock import MagicMock

import pytest

from backend.database import (
    postgres_cursor,
    cassandra_session,
)


def test_postgres_cursor(monkeypatch):
    connection = MagicMock()

    monkeypatch.setattr(
        "backend.database.get_connection",
        lambda: connection,
    )

    with postgres_cursor() as cursor:
        assert cursor is not None

    connection.__exit__.assert_called_once()


def test_cassandra_session(monkeypatch):
    cluster = MagicMock()

    monkeypatch.setattr(
        "backend.database.get_cluster",
        lambda: cluster,
    )

    with cassandra_session() as session:
        assert session is cluster.connect.return_value

    cluster.shutdown.assert_called_once()


def test_cassandra_connection_failure(monkeypatch):
    cluster = MagicMock()
    cluster.connect.side_effect = ConnectionError()

    monkeypatch.setattr(
        "backend.database.get_cluster",
        lambda: cluster,
    )

    with pytest.raises(ConnectionError):
        with cassandra_session():
            pass

    cluster.shutdown.assert_called_once()
