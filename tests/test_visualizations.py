
"""Tests des visualisations Streamlit."""

import pandas as pd
import pytest
import pydeck as pdk
from plotly.graph_objects import Figure

from frontend.visualizations import (
    vehicle_map,
    battery_distribution,
    range_distribution,
    battery_status_chart,
    availability_chart,
    history_chart,
)


@pytest.fixture
def vehicles():
    return pd.DataFrame({
        "vehicle_id": ["bike-1", "bike-2", "bike-3", "bike-4"],
        "vehicle_type": ["dott_bicycle"] * 4,
        "latitude": [48.85, 48.86, 48.87, 48.88],
        "longitude": [2.35, 2.36, 2.37, 2.38],
        "battery_percent": [15, 30, 80, None],
        "range_km": [5, 20, 60, None],
        "battery_status": [
            "critical", "low", "good", "unknown"
        ],
        "is_available": [True, False, True, None],
    })


def test_vehicle_map(vehicles):
    result = vehicle_map(vehicles)

    assert isinstance(result, pdk.Deck)
    assert len(result.layers) == 1
    assert result.layers[0].pickable is True


def test_map_colors(vehicles):
    result = vehicle_map(vehicles)

    colors = [row["color"] for row in result.layers[0].data]

    assert colors[0] == [220, 38, 38, 210]
    assert colors[1] == [245, 158, 11, 210]
    assert colors[2] == [22, 163, 74, 210]
    assert colors[3] == [148, 163, 184, 180]


def test_battery_distribution(vehicles):
    result = battery_distribution(vehicles)

    assert isinstance(result, Figure)
    assert result.data[0].type == "histogram"


def test_range_distribution(vehicles):
    result = range_distribution(vehicles)

    assert isinstance(result, Figure)
    assert result.data[0].type == "histogram"


def test_battery_status_chart(vehicles):
    result = battery_status_chart(vehicles)

    assert isinstance(result, Figure)
    assert result.data[0].type == "pie"


def test_availability_chart(vehicles):
    result = availability_chart(vehicles)

    assert isinstance(result, Figure)
    assert len(result.data) > 0


def test_history_chart():
    data = pd.DataFrame({
        "ingested_at": [
            "2026-12-04T10:00:00Z",
            "2026-12-04T10:05:00Z",
        ],
        "average_battery": [53.5, 53.2],
    })

    result = history_chart(
        data,
        "average_battery",
        "Historique",
        "Batterie (%)",
    )

    assert isinstance(result, Figure)
    assert len(result.data[0].y) == 2
