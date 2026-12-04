
"""Client HTTP utilisé par le dashboard Streamlit."""

import os

import requests
from dotenv import load_dotenv


load_dotenv()


class APIError(Exception):
    """Erreur de communication avec FastAPI."""


def get_api_url():
    """Retourne l'adresse configurable du backend."""

    return os.getenv(
        "API_BASE_URL",
        "http://127.0.0.1:8000",
    ).rstrip("/")


def fetch_data(endpoint, params=None):
    """Récupère les données JSON depuis FastAPI."""

    url = f"{get_api_url()}/{endpoint.lstrip('/')}"

    try:
        response = requests.get(
            url,
            params=params,
            timeout=30,
        )

        response.raise_for_status()

        return response.json()

    except (requests.RequestException, ValueError) as exc:
        raise APIError(
            f"Impossible de récupérer {endpoint}"
        ) from exc


def get_health():
    return fetch_data("/health")


def get_kpis():
    return fetch_data("/kpis")


def get_weather():
    return fetch_data("/weather")


def get_vehicles(filters=None):
    params = {
        "limit": 10000,
        "offset": 0,
    }

    if filters:
        params.update({
            key: value
            for key, value in filters.items()
            if value is not None
        })

    return fetch_data("/vehicles", params)


def get_history(days=1):
    return fetch_data(
        "/history",
        {"days": days, "limit": 10000},
    )


def get_vehicle_history(vehicle_id, days=1):
    return fetch_data(
        f"/vehicles/{vehicle_id}/history",
        {"days": days, "limit": 1000},
    )
