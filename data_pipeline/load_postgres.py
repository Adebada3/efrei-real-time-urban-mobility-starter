
"""Chargement des données dans PostgreSQL."""

import logging
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import psycopg
from dotenv import load_dotenv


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
    "is_disabled",
    "is_reserved",
    "is_available",
    "battery_status",
    "last_reported",
    "ingested_at",
]


def get_connection():
    """Ouvre une connexion PostgreSQL."""

    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5434")),
        dbname=os.getenv("POSTGRES_DB", "mobility_db"),
        user=os.getenv("POSTGRES_USER", "mobility_user"),
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )


def sql_value(value):
    """Convertit les valeurs Pandas en valeurs SQL."""

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        return value.item()

    return value


def normalize_weather_time(value):
    """Convertit l'heure météo de Paris en date UTC."""

    if pd.isna(value):
        return None

    timestamp = pd.Timestamp(value)

    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize(
            ZoneInfo("Europe/Paris"),
            ambiguous="NaT",
            nonexistent="NaT",
        )

    if pd.isna(timestamp):
        return None

    return timestamp.tz_convert("UTC").to_pydatetime()


def load_postgres(df):
    """Enregistre le dernier état des véhicules."""

    if df.empty:
        raise ValueError(
            "Impossible de charger un DataFrame vide."
        )

    records = [
        tuple(sql_value(value) for value in row)
        for row in df[VEHICLE_COLUMNS].itertuples(
            index=False,
            name=None,
        )
    ]

    weather = df.iloc[0]

    weather_values = (
        sql_value(weather["temperature"]),
        sql_value(weather["humidity"]),
        sql_value(weather["precipitation"]),
        sql_value(weather["wind_speed"]),
        normalize_weather_time(weather["weather_time"]),
        sql_value(weather["ingested_at"]),
    )

    with get_connection() as conn:

        with conn.cursor() as cursor:

            # Remplace le précédent instantané.
            # La transaction protège les anciennes données
            # si une erreur survient pendant le chargement.
            cursor.execute("DELETE FROM vehicles")

            cursor.executemany(
                """
                INSERT INTO vehicles (
                    vehicle_id,
                    vehicle_type,
                    latitude,
                    longitude,
                    battery_percent,
                    range_km,
                    is_disabled,
                    is_reserved,
                    is_available,
                    battery_status,
                    last_reported,
                    ingested_at
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s
                )
                """,
                records,
            )

            cursor.execute(
                """
                INSERT INTO weather (
                    id,
                    temperature,
                    humidity,
                    precipitation,
                    wind_speed,
                    weather_time,
                    ingested_at
                )
                VALUES (1, %s, %s, %s, %s, %s, %s)

                ON CONFLICT (id)
                DO UPDATE SET
                    temperature = EXCLUDED.temperature,
                    humidity = EXCLUDED.humidity,
                    precipitation = EXCLUDED.precipitation,
                    wind_speed = EXCLUDED.wind_speed,
                    weather_time = EXCLUDED.weather_time,
                    ingested_at = EXCLUDED.ingested_at
                """,
                weather_values,
            )

    logger.info(
        "PostgreSQL : %s véhicules enregistrés",
        len(records),
    )

    return len(records)
