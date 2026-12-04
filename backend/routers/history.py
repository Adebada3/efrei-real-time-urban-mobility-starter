
"""Consultation des historiques Cassandra."""

import logging
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query

from backend.database import cassandra_session
from backend.schemas import MobilityHistory, VehicleHistory


logger = logging.getLogger(__name__)

router = APIRouter(tags=["History"])


def get_dates(days):
    """Retourne les dates UTC à interroger."""

    today = datetime.now(timezone.utc).date()

    return [
        today - timedelta(days=offset)
        for offset in range(days)
    ]


def serialize_row(row):
    """Convertit une ligne Cassandra en dictionnaire."""

    result = row._asdict()

    result["snapshot_date"] = str(
        result["snapshot_date"]
    )

    for field in ("ingested_at", "last_reported"):
        value = result.get(field)

        if isinstance(value, datetime):
            if value.tzinfo is None:
                result[field] = value.replace(
                    tzinfo=timezone.utc
                )

    return result


@router.get(
    "/history",
    response_model=list[MobilityHistory],
)
def get_history(
    days: int = Query(default=1, ge=1, le=30),
    limit: int = Query(default=1000, ge=1, le=10000),
):
    """Retourne l'historique global des indicateurs."""

    results = []

    try:
        with cassandra_session() as session:

            for snapshot_date in get_dates(days):

                remaining = limit - len(results)

                if remaining <= 0:
                    break

                rows = session.execute(
                    """
                    SELECT *
                    FROM mobility_history
                    WHERE snapshot_date = %s
                    LIMIT %s
                    """,
                    (snapshot_date, remaining),
                )

                results.extend(
                    serialize_row(row) for row in rows
                )

    except Exception as exc:
        logger.exception("Erreur historique global")

        raise HTTPException(
            status_code=503,
            detail="Cassandra indisponible",
        ) from exc

    return sorted(
        results,
        key=lambda row: row["ingested_at"],
    )


@router.get(
    "/vehicles/{vehicle_id}/history",
    response_model=list[VehicleHistory],
)
def get_vehicle_history(
    vehicle_id: str,
    days: int = Query(default=1, ge=1, le=30),
    limit: int = Query(default=1000, ge=1, le=10000),
):
    """Retourne l'historique d'un véhicule."""

    results = []

    try:
        with cassandra_session() as session:

            for snapshot_date in get_dates(days):

                remaining = limit - len(results)

                if remaining <= 0:
                    break

                rows = session.execute(
                    """
                    SELECT *
                    FROM vehicle_history
                    WHERE vehicle_id = %s
                    AND snapshot_date = %s
                    LIMIT %s
                    """,
                    (
                        vehicle_id,
                        snapshot_date,
                        remaining,
                    ),
                )

                results.extend(
                    serialize_row(row) for row in rows
                )

    except Exception as exc:
        logger.exception("Erreur historique véhicule")

        raise HTTPException(
            status_code=503,
            detail="Cassandra indisponible",
        ) from exc

    return sorted(
        results,
        key=lambda row: row["ingested_at"],
    )
