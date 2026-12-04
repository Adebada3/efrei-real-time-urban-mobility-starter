
"""Modèles de réponse de l'API."""

from datetime import datetime

from pydantic import BaseModel


class Vehicle(BaseModel):
    vehicle_id: str
    vehicle_type: str
    latitude: float
    longitude: float
    battery_percent: float | None = None
    range_km: float | None = None
    is_disabled: bool | None = None
    is_reserved: bool | None = None
    is_available: bool | None = None
    battery_status: str
    last_reported: datetime | None = None
    ingested_at: datetime


class MobilityKPIs(BaseModel):
    total_vehicles: int
    available_vehicles: int
    disabled_vehicles: int
    reserved_vehicles: int
    critical_vehicles: int
    unknown_battery_vehicles: int
    average_battery: float | None = None
    average_range_km: float | None = None
    availability_rate: float | None = None
    last_update: datetime | None = None


class Weather(BaseModel):
    temperature: float | None = None
    humidity: float | None = None
    precipitation: float | None = None
    wind_speed: float | None = None
    weather_time: datetime | None = None
    ingested_at: datetime


class MobilityHistory(BaseModel):
    snapshot_date: str
    ingested_at: datetime
    total_vehicles: int
    available_vehicles: int
    disabled_vehicles: int
    reserved_vehicles: int
    critical_vehicles: int
    unknown_battery_vehicles: int
    average_battery: float | None = None
    average_range_km: float | None = None
    availability_rate: float | None = None
    temperature: float | None = None
    humidity: float | None = None
    precipitation: float | None = None
    wind_speed: float | None = None


class VehicleHistory(Vehicle):
    snapshot_date: str
