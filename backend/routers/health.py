
"""Endpoints de surveillance des services."""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from backend.database import (
    postgres_cursor,
    cassandra_session,
)


logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get("/health")
def health():
    """Vérifie la disponibilité des bases de données."""

    services = {
        "api": "up",
        "postgres": "down",
        "cassandra": "down",
    }

    try:
        with postgres_cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()

        services["postgres"] = "up"

    except Exception:
        logger.exception("PostgreSQL indisponible")

    try:
        with cassandra_session() as session:
            session.execute(
                """
                SELECT test_id
                FROM replication_test
                WHERE test_id = %s
                """,
                ("initial-test",),
            ).one()

        services["cassandra"] = "up"

    except Exception:
        logger.exception("Cassandra indisponible")

    healthy = all(
        status == "up"
        for status in services.values()
    )

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "healthy" if healthy else "degraded",
            "services": services,
        },
    )
