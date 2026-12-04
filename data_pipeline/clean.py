
"""Nettoyage et enrichissement des données de mobilité."""

from datetime import datetime, timezone

import pandas as pd

from data_pipeline.transform import (
    to_number,
    normalize_battery,
    normalize_range,
    battery_status,
    is_available,
    valid_coordinates,
)


COLUMNS = [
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
    "temperature",
    "humidity",
    "precipitation",
    "wind_speed",
    "weather_time",
    "ingested_at",
]


def normalize_boolean(value):
    """Normalise les booléens GBFS."""

    if isinstance(value, bool):
        return value

    if isinstance(value, int) and value in (0, 1):
        return bool(value)

    return None


def normalize_timestamp(value):
    """Convertit un timestamp Unix en date UTC."""

    number = to_number(value)

    if number is None or number <= 0:
        return None

    timestamp = pd.to_datetime(
        number,
        unit="s",
        utc=True,
        errors="coerce",
    )

    if pd.isna(timestamp):
        return None

    return timestamp.isoformat()


def clean_vehicles(vehicles, weather):
    """Nettoie et enrichit les véhicules avec la météo."""

    current = weather.get("current", {})
    ingested_at = datetime.now(timezone.utc).isoformat()

    records = []

    for vehicle in vehicles:

        if not isinstance(vehicle, dict):
            continue

        vehicle_id = vehicle.get("bike_id")
        lat = vehicle.get("lat")
        lon = vehicle.get("lon")

        if not isinstance(vehicle_id, str):
            continue

        if not vehicle_id.strip():
            continue

        if not valid_coordinates(lat, lon):
            continue

        battery = normalize_battery(
            vehicle.get("current_fuel_percent")
        )

        autonomy = normalize_range(
            vehicle.get("current_range_meters")
        )

        disabled = normalize_boolean(
            vehicle.get("is_disabled")
        )

        reserved = normalize_boolean(
            vehicle.get("is_reserved")
        )

        records.append({
            "vehicle_id": vehicle_id.strip(),
            "vehicle_type": (
                vehicle.get("vehicle_type_id") or "unknown"
            ),
            "latitude": to_number(lat),
            "longitude": to_number(lon),
            "battery_percent": battery,
            "range_km": autonomy,
            "is_disabled": disabled,
            "is_reserved": reserved,
            "is_available": is_available(disabled, reserved),
            "battery_status": battery_status(battery),
            "last_reported": normalize_timestamp(
                vehicle.get("last_reported")
            ),
            "temperature": to_number(
                current.get("temperature_2m")
            ),
            "humidity": to_number(
                current.get("relative_humidity_2m")
            ),
            "precipitation": to_number(
                current.get("precipitation")
            ),
            "wind_speed": to_number(
                current.get("wind_speed_10m")
            ),
            "weather_time": current.get("time"),
            "ingested_at": ingested_at,
        })

    df = pd.DataFrame(records, columns=COLUMNS)

    df = df.sort_values(
        "last_reported",
        ascending=True,
        na_position="first",
    )

    df = df.drop_duplicates(
        subset=["vehicle_id"],
        keep="last",
    )

    return df.reset_index(drop=True)
