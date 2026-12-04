
"""Consultation et filtrage des véhicules."""

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from backend.database import postgres_cursor
from backend.schemas import Vehicle


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/vehicles",
    tags=["Vehicles"],
)


@router.get("", response_model=list[Vehicle])
def get_vehicles(
    battery_min: float | None = Query(
        default=None, ge=0, le=100
    ),
    battery_max: float | None = Query(
        default=None, ge=0, le=100
    ),
    range_min: float | None = Query(
        default=None, ge=0
    ),
    range_max: float | None = Query(
        default=None, ge=0
    ),
    available: bool | None = None,
    vehicle_type: str | None = None,
    battery_status: Literal[
        "critical", "low", "good", "unknown"
    ] | None = None,
    limit: int = Query(
        default=100, ge=1, le=10000
    ),
    offset: int = Query(default=0, ge=0),
):
    """Retourne les véhicules correspondant aux filtres."""

    if (
        battery_min is not None
        and battery_max is not None
        and battery_min > battery_max
    ):
        raise HTTPException(
            status_code=422,
            detail="Intervalle de batterie invalide",
        )

    if (
        range_min is not None
        and range_max is not None
        and range_min > range_max
    ):
        raise HTTPException(
            status_code=422,
            detail="Intervalle d'autonomie invalide",
        )

    conditions = []
    params = []

    filters = [
        ("battery_percent >= %s", battery_min),
        ("battery_percent <= %s", battery_max),
        ("range_km >= %s", range_min),
        ("range_km <= %s", range_max),
        ("is_available = %s", available),
        ("vehicle_type = %s", vehicle_type),
        ("battery_status = %s", battery_status),
    ]

    for condition, value in filters:
        if value is not None:
            conditions.append(condition)
            params.append(value)

    query = "SELECT * FROM vehicles"

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY vehicle_id LIMIT %s OFFSET %s"

    params.extend([limit, offset])

    try:
        with postgres_cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()

    except Exception as exc:
        logger.exception("Erreur de lecture des véhicules")

        raise HTTPException(
            status_code=503,
            detail="PostgreSQL indisponible",
        ) from exc


@router.get(
    "/critical",
    response_model=list[Vehicle],
)
def get_critical_vehicles(
    limit: int = Query(
        default=100, ge=1, le=10000
    ),
    offset: int = Query(default=0, ge=0),
):
    """Retourne les véhicules avec moins de 20 % de batterie."""

    try:
        with postgres_cursor() as cursor:
            cursor.execute(
                """
                SELECT *
                FROM vehicles
                WHERE battery_percent < 20
                ORDER BY battery_percent ASC, vehicle_id
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            )

            return cursor.fetchall()

    except Exception as exc:
        logger.exception("Erreur véhicules critiques")

        raise HTTPException(
            status_code=503,
            detail="PostgreSQL indisponible",
        ) from exc


@router.get(
    "/{vehicle_id}",
    response_model=Vehicle,
)
def get_vehicle(vehicle_id: str):
    """Retourne les détails d'un véhicule."""

    try:
        with postgres_cursor() as cursor:
            cursor.execute(
                """
                SELECT *
                FROM vehicles
                WHERE vehicle_id = %s
                """,
                (vehicle_id,),
            )

            vehicle = cursor.fetchone()

    except Exception as exc:
        logger.exception("Erreur lecture véhicule")

        raise HTTPException(
            status_code=503,
            detail="PostgreSQL indisponible",
        ) from exc

    if vehicle is None:
        raise HTTPException(
            status_code=404,
            detail="Véhicule introuvable",
        )

    return vehicle
