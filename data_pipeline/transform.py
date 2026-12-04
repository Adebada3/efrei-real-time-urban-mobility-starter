
"""Règles de transformation des données de mobilité."""

import math


def to_number(value):
    """Convertit une valeur en nombre valide."""
    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(value)
    except (ValueError, TypeError):
        return None

    return number if math.isfinite(number) else None


def normalize_battery(value):
    """Convertit une batterie GBFS de 0-1 vers 0-100 %."""
    number = to_number(value)

    if number is None or not 0 <= number <= 1:
        return None

    return round(number * 100, 2)


def normalize_range(value):
    """Convertit une autonomie en mètres vers des kilomètres."""
    number = to_number(value)

    if number is None or number < 0:
        return None

    return round(number / 1000, 3)


def battery_status(battery):
    """Détermine le niveau de batterie en pourcentage."""
    if battery is None:
        return "unknown"

    if battery < 20:
        return "critical"

    if battery < 40:
        return "low"

    return "good"


def is_available(is_disabled, is_reserved):
    """Estime la disponibilité du véhicule."""
    if is_disabled is True or is_reserved is True:
        return False

    if is_disabled is False and is_reserved is False:
        return True

    return None


def valid_coordinates(lat, lon):
    """Vérifie la validité des coordonnées GPS."""
    latitude = to_number(lat)
    longitude = to_number(lon)

    if latitude is None or longitude is None:
        return False

    return (
        -90 <= latitude <= 90
        and -180 <= longitude <= 180
    )
