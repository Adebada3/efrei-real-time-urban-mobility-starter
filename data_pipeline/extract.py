
"""Extraction des données Dott et Open-Meteo."""

import logging

from starter.api.dott_api import get_vehicles
from starter.api.weather_api import get_current_weather

logger = logging.getLogger(__name__)


def extract_data():
    """Récupère les données des deux sources ouvertes."""

    logger.info("Collecte des véhicules Dott")

    vehicles = get_vehicles()

    if not isinstance(vehicles, list) or not vehicles:
        raise ValueError("Aucun véhicule valide récupéré.")

    logger.info("%s véhicules récupérés", len(vehicles))

    logger.info("Collecte de la météo Open-Meteo")

    weather = get_current_weather()

    if not isinstance(weather.get("current"), dict):
        raise ValueError("Données météo invalides.")

    return vehicles, weather
