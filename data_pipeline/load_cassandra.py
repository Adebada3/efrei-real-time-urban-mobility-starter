
"""Historisation des données de mobilité dans Cassandra."""

import logging
import os
from pathlib import Path

import pandas as pd

from cassandra import ConsistencyLevel
from cassandra.cluster import Cluster
from cassandra.concurrent import execute_concurrent_with_args
from cassandra.policies import (
    WhiteListRoundRobinPolicy,
    DCAwareRoundRobinPolicy,
)
from dotenv import load_dotenv

from data_pipeline.load_postgres import sql_value


ROOT_DIR = Path(__file__).resolve().parents[1]

load_dotenv(ROOT_DIR / ".env")

logger = logging.getLogger(__name__)


VEHICLE_COLUMNS = [
    "vehicle_id",
    "vehicle_type",
    "latitude",
    "longitude",
    "battery_percent",
    "range_km",
    "battery_status",
    "is_disabled",
    "is_reserved",
    "is_available",
    "last_reported",
]


def get_cluster():
    """Configure la connexion au cluster Cassandra."""

    hosts = os.getenv(
        "CASSANDRA_HOST", "127.0.0.1"
    ).split(",")

    hosts = [host.strip() for host in hosts]

    port = int(os.getenv("CASSANDRA_PORT", "9042"))

    datacenter = os.getenv(
        "CASSANDRA_DATACENTER", "datacenter1"
    )

    if hosts == ["127.0.0.1"]:
        policy = WhiteListRoundRobinPolicy(hosts)
    else:
        policy = DCAwareRoundRobinPolicy(
            local_dc=datacenter
        )

    return Cluster(
        contact_points=hosts,
        port=port,
        load_balancing_policy=policy,
        connect_timeout=10,
        protocol_version=4,
    )


def to_utc_datetime(value):
    """Convertit une date Pandas en date Python UTC."""

    if pd.isna(value):
        return None

    timestamp = pd.Timestamp(value)

    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")

    return timestamp.to_pydatetime()


def build_vehicle_records(df, ingested_at):
    """Prépare les observations individuelles."""

    records = []

    for row in df[VEHICLE_COLUMNS].itertuples(
        index=False,
        name=None,
    ):
        values = [sql_value(value) for value in row]

        values[-1] = to_utc_datetime(values[-1])

        records.append(
            (
                values[0],
                ingested_at.date(),
                ingested_at,
                *values[1:],
            )
        )

    return records


def build_mobility_record(df, ingested_at):
    """Calcule les indicateurs globaux d'une collecte."""

    total = len(df)

    available = int(
        df["is_available"].eq(True).sum()
    )

    disabled = int(
        df["is_disabled"].eq(True).sum()
    )

    reserved = int(
        df["is_reserved"].eq(True).sum()
    )

    critical = int(
        df["battery_percent"].lt(20).sum()
    )

    unknown = int(
        df["battery_percent"].isna().sum()
    )

    weather = df.iloc[0]

    return (
        ingested_at.date(),
        ingested_at,
        total,
        available,
        disabled,
        reserved,
        critical,
        unknown,
        sql_value(df["battery_percent"].mean()),
        sql_value(df["range_km"].mean()),
        round(available * 100 / total, 2),
        sql_value(weather["temperature"]),
        sql_value(weather["humidity"]),
        sql_value(weather["precipitation"]),
        sql_value(weather["wind_speed"]),
    )


def load_cassandra(df):
    """Enregistre un instantané complet dans Cassandra."""

    if df.empty:
        raise ValueError(
            "Impossible d'historiser un DataFrame vide."
        )

    ingested_at = to_utc_datetime(
        df.iloc[0]["ingested_at"]
    )

    records = build_vehicle_records(
        df, ingested_at
    )

    mobility_record = build_mobility_record(
        df, ingested_at
    )

    cluster = get_cluster()

    try:
        session = cluster.connect(
            os.getenv("CASSANDRA_KEYSPACE", "mobility")
        )

        session.default_timeout = 30

        vehicle_statement = session.prepare(
            """
            INSERT INTO vehicle_history (
                vehicle_id,
                snapshot_date,
                ingested_at,
                vehicle_type,
                latitude,
                longitude,
                battery_percent,
                range_km,
                battery_status,
                is_disabled,
                is_reserved,
                is_available,
                last_reported
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?
            )
            """
        )

        vehicle_statement.consistency_level = (
            ConsistencyLevel.QUORUM
        )

        execute_concurrent_with_args(
            session,
            vehicle_statement,
            records,
            concurrency=32,
            raise_on_first_error=True,
        )

        mobility_statement = session.prepare(
            """
            INSERT INTO mobility_history (
                snapshot_date,
                ingested_at,
                total_vehicles,
                available_vehicles,
                disabled_vehicles,
                reserved_vehicles,
                critical_vehicles,
                unknown_battery_vehicles,
                average_battery,
                average_range_km,
                availability_rate,
                temperature,
                humidity,
                precipitation,
                wind_speed
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?
            )
            """
        )

        mobility_statement.consistency_level = (
            ConsistencyLevel.QUORUM
        )

        session.execute(
            mobility_statement,
            mobility_record,
        )

        logger.info(
            "Cassandra : %s observations historisées",
            len(records),
        )

        logger.info(
            "Cassandra : indicateurs historiques enregistrés"
        )

        return len(records)

    finally:
        cluster.shutdown()
