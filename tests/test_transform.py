
import pytest

from data_pipeline.transform import (
    to_number,
    normalize_battery,
    normalize_range,
    battery_status,
    is_available,
    valid_coordinates,
)


@pytest.mark.parametrize(
    "value, expected",
    [
        (0.88, 88.0),
        (0.41, 41.0),
        (0, 0.0),
        (1, 100.0),
        (None, None),
        (-0.5, None),
        (1.5, None),
        ("invalid", None),
    ],
)
def test_normalize_battery(value, expected):
    assert normalize_battery(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (67562, 67.562),
        (29304, 29.304),
        (0, 0.0),
        (-100, None),
        (None, None),
        ("invalid", None),
    ],
)
def test_normalize_range(value, expected):
    assert normalize_range(value) == expected


@pytest.mark.parametrize(
    "battery, expected",
    [
        (0, "critical"),
        (19.9, "critical"),
        (20, "low"),
        (39.9, "low"),
        (40, "good"),
        (100, "good"),
        (None, "unknown"),
    ],
)
def test_battery_status(battery, expected):
    assert battery_status(battery) == expected


@pytest.mark.parametrize(
    "disabled, reserved, expected",
    [
        (False, False, True),
        (True, False, False),
        (False, True, False),
        (True, True, False),
        (None, False, None),
        (False, None, None),
    ],
)
def test_is_available(disabled, reserved, expected):
    assert is_available(disabled, reserved) == expected


@pytest.mark.parametrize(
    "lat, lon, expected",
    [
        (48.8566, 2.3522, True),
        (100, 2.3522, False),
        (48.8566, 200, False),
        (None, 2.3522, False),
        ("invalid", 2.3522, False),
    ],
)
def test_valid_coordinates(lat, lon, expected):
    assert valid_coordinates(lat, lon) == expected


@pytest.mark.parametrize(
    "value",
    [True, False, "nan", "inf", None, "invalid"],
)
def test_invalid_numbers(value):
    assert to_number(value) is None
