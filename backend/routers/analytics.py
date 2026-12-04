
"""Indicateurs métier et données météorologiques."""

import logging

from fastapi import APIRouter, HTTPException

from backend.database import postgres_cursor
from backend.schemas import MobilityKPIs, Weather


logger = logging.getLogger(__name__)

router = APIRouter(tags=["Analytics"])


@router.get("/kpis", response_model=MobilityKPIs)
def get_kpis():
    """Retourne les indicateurs actuels de mobilité."""

    try:
        with postgres_cursor() as cursor:
            cursor.execute(
                "SELECT * FROM v_mobility_kpis"
            )

            result = cursor.fetchone()

    except Exception as exc:
        logger.exception("Erreur lecture KPI")

        raise HTTPException(
            status_code=503,
            detail="PostgreSQL indisponible",
        ) from exc

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Indicateurs indisponibles",
        )

    return result


@router.get("/weather", response_model=Weather)
def get_weather():
    """Retourne les dernières données météorologiques."""

    try:
        with postgres_cursor() as cursor:
            cursor.execute(
                "SELECT * FROM weather WHERE id = 1"
            )

            result = cursor.fetchone()

    except Exception as exc:
        logger.exception("Erreur lecture météo")

        raise HTTPException(
            status_code=503,
            detail="PostgreSQL indisponible",
        ) from exc

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Données météo indisponibles",
        )

    return result
