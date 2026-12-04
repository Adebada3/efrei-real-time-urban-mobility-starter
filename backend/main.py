
"""API REST du projet Real-Time Urban Mobility Intelligence."""

from fastapi import FastAPI
from backend.routers import (
    health,
    vehicles,
    analytics,
    history,
)

app = FastAPI(
    title="Real-Time Urban Mobility Intelligence",
    description=(
        "API de suivi des véhicules Dott à Paris, "
        "des batteries, de la disponibilité, "
        "des conditions météorologiques et de "
        "l'historique de mobilité urbaine."
    ),
    version="1.0.0",
    openapi_tags=[
        {
            "name": "General",
            "description": "Informations générales de l'API",
        },
        {
            "name": "Health",
            "description": "État des services",
        },
        {
            "name": "Vehicles",
            "description": "Consultation et filtrage des véhicules",
        },
        {
            "name": "Analytics",
            "description": "Indicateurs métier et météo",
        },
        {
            "name": "History",
            "description": "Historique stocké dans Cassandra",
        },
    ],
)


@app.get("/", tags=["General"])
def root():
    """Présente le service et sa documentation."""

    return {
        "service": "Urban Mobility Intelligence API",
        "version": "1.0.0",
        "status": "running",
        "documentation": "/docs",
        "redoc": "/redoc",
    }


app.include_router(health.router)
app.include_router(vehicles.router)
app.include_router(analytics.router)
app.include_router(history.router)