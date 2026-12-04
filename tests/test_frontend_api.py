
"""Tests du client HTTP du dashboard."""

from unittest.mock import Mock

import pytest
import requests

from frontend import api_client


@pytest.fixture
def mock_request(monkeypatch):
    response = Mock()
    response.json.return_value = {"status": "ok"}

    request = Mock(return_value=response)

    monkeypatch.setattr(
        api_client.requests,
        "get",
        request,
    )

    return request


def test_default_api_url(monkeypatch):
    monkeypatch.delenv(
        "API_BASE_URL",
        raising=False,
    )

    assert api_client.get_api_url() == (
        "http://127.0.0.1:8000"
    )


def test_custom_api_url(monkeypatch):
    monkeypatch.setenv(
        "API_BASE_URL",
        "http://backend:8000/",
    )

    assert api_client.get_api_url() == (
        "http://backend:8000"
    )


def test_fetch_data(mock_request):
    result = api_client.fetch_data("/health")

    assert result == {"status": "ok"}

    mock_request.return_value.raise_for_status.assert_called_once()


@pytest.mark.parametrize(
    "error",
    [
        requests.ConnectionError(),
        requests.Timeout(),
        requests.HTTPError(),
        ValueError(),
    ],
)
def test_api_error(monkeypatch, error):
    request = Mock(side_effect=error)

    monkeypatch.setattr(
        api_client.requests,
        "get",
        request,
    )

    with pytest.raises(api_client.APIError):
        api_client.fetch_data("/health")


@pytest.mark.parametrize(
    "function, endpoint",
    [
        (api_client.get_health, "/health"),
        (api_client.get_kpis, "/kpis"),
        (api_client.get_weather, "/weather"),
    ],
)
def test_simple_endpoints(
    monkeypatch, function, endpoint
):
    fetch = Mock(return_value={})

    monkeypatch.setattr(
        api_client,
        "fetch_data",
        fetch,
    )

    function()

    fetch.assert_called_once_with(endpoint)


def test_get_vehicles(monkeypatch):
    fetch = Mock(return_value=[])

    monkeypatch.setattr(
        api_client,
        "fetch_data",
        fetch,
    )

    api_client.get_vehicles()

    fetch.assert_called_once_with(
        "/vehicles",
        {"limit": 10000, "offset": 0},
    )


def test_get_filtered_vehicles(monkeypatch):
    fetch = Mock(return_value=[])

    monkeypatch.setattr(
        api_client,
        "fetch_data",
        fetch,
    )

    api_client.get_vehicles({
        "battery_max": 20,
        "available": True,
        "range_min": None,
    })

    fetch.assert_called_once_with(
        "/vehicles",
        {
            "limit": 10000,
            "offset": 0,
            "battery_max": 20,
            "available": True,
        },
    )


def test_get_history(monkeypatch):
    fetch = Mock(return_value=[])

    monkeypatch.setattr(
        api_client,
        "fetch_data",
        fetch,
    )

    api_client.get_history(7)

    fetch.assert_called_once_with(
        "/history",
        {"days": 7, "limit": 10000},
    )


def test_get_vehicle_history(monkeypatch):
    fetch = Mock(return_value=[])

    monkeypatch.setattr(
        api_client,
        "fetch_data",
        fetch,
    )

    api_client.get_vehicle_history(
        "bike-001", 3
    )

    fetch.assert_called_once_with(
        "/vehicles/bike-001/history",
        {"days": 3, "limit": 1000},
    )
