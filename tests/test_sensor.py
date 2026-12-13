"""Tests for the sensor platform."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from custom_components.creality_box_control.sensor import (
    ENTITY_DESCRIPTIONS,
    MAX_PERCENTAGE,
    CrealityBoxSensor,
    CrealityBoxSensorEntityDescription,
    PrinterState,
    _clamp_duration,
    _clamp_percentage,
    _finite_float,
    _map_state,
    _non_empty_str,
    async_setup_entry,
)
from tests import TEST_HOST

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant

EXPECTED_SENSOR_VALUES: dict[str, int | float | str] = {
    "wanip": TEST_HOST,
    "state": PrinterState.PRINTING,
    "print_job_time": 7200,
    "print_left_time": 3600,
    "print_name": "MyPrint.gcode",
    "nozzle_temp": 212.0,
    "bed_temp": 60.0,
    "print_progress": 56,
}


@pytest.mark.parametrize(
    "entity_description",
    ENTITY_DESCRIPTIONS,
    ids=lambda d: d.key,
)
async def test_sensor(
    coordinator: MagicMock,
    entity_description: CrealityBoxSensorEntityDescription,
) -> None:
    """Test every production sensor EntityDescription against real BoxInfo."""
    sensor = CrealityBoxSensor(
        coordinator=coordinator, entity_description=entity_description
    )
    assert sensor.native_value == EXPECTED_SENSOR_VALUES[entity_description.key]


async def test_sensor_returns_none_when_data_missing(coordinator: MagicMock) -> None:
    """Test native_value returns None if coordinator has no data."""
    coordinator.data = None
    sensor = CrealityBoxSensor(
        coordinator=coordinator, entity_description=ENTITY_DESCRIPTIONS[0]
    )
    assert sensor.native_value is None


async def test_sensor_sanitizes_edge_case_telemetry(
    coordinator: MagicMock, mock_box_info: BoxInfo
) -> None:
    """Test sensors sanitize blank strings, non-finite temps, and progress bounds."""
    coordinator.data = mock_box_info.model_copy(
        update={
            "wanip": "   ",
            "print_name": "",
            "nozzle_temp": math.nan,
            "bed_temp": math.inf,
            "print_progress": 142,
        }
    )
    sensors = {
        desc.key: CrealityBoxSensor(coordinator=coordinator, entity_description=desc)
        for desc in ENTITY_DESCRIPTIONS
    }

    assert sensors["wanip"].native_value is None
    assert sensors["print_name"].native_value is None
    assert sensors["nozzle_temp"].native_value is None
    assert sensors["bed_temp"].native_value is None
    assert sensors["print_progress"].native_value == MAX_PERCENTAGE


async def test_sensor_setup_entry(hass: HomeAssistant, coordinator: MagicMock) -> None:
    """Test the async_setup_entry function."""
    entry = MagicMock()
    entry.runtime_data = coordinator
    async_add_entities = MagicMock()

    await async_setup_entry(hass, entry, async_add_entities)

    sensors = list(async_add_entities.call_args[0][0])

    assert async_add_entities.call_count == 1
    assert len(sensors) == len(ENTITY_DESCRIPTIONS)


@pytest.mark.parametrize(
    ("seconds", "expected_output"),
    [
        (None, None),
        (-10, 0),
        (0, 0),
        (30, 30),
        (3666, 3666),
    ],
)
def test_clamp_duration(seconds: int | None, expected_output: int | None) -> None:
    """Test the _clamp_duration helper."""
    assert _clamp_duration(seconds) == expected_output


@pytest.mark.parametrize(
    ("value", "expected_output"),
    [
        (-5, 0),
        (0, 0),
        (42, 42),
        (100, 100),
        (150, 100),
    ],
)
def test_clamp_percentage(value: int, expected_output: int) -> None:
    """Test the _clamp_percentage helper."""
    assert _clamp_percentage(value) == expected_output


@pytest.mark.parametrize(
    ("value", "expected_output"),
    [
        (0.0, 0.0),
        (212.5, 212.5),
        (math.nan, None),
        (math.inf, None),
        (-math.inf, None),
    ],
)
def test_finite_float(value: float, expected_output: float | None) -> None:
    """Test the _finite_float helper."""
    assert _finite_float(value) == expected_output


@pytest.mark.parametrize(
    ("value", "expected_output"),
    [
        ("", None),
        ("   ", None),
        ("  MyPrint.gcode  ", "MyPrint.gcode"),
    ],
)
def test_non_empty_str(value: str, expected_output: str | None) -> None:
    """Test the _non_empty_str helper."""
    assert _non_empty_str(value) == expected_output


@pytest.mark.parametrize(
    ("state", "connect", "expected_output"),
    [
        (1, 1, PrinterState.PRINTING),
        (4, 1, PrinterState.STOPPING),
        (5, 1, PrinterState.SUSPENDING),
        (0, 1, PrinterState.IDLE),
        (1, 0, PrinterState.OFFLINE),
        (4, 0, PrinterState.OFFLINE),
        (5, 0, PrinterState.OFFLINE),
        (0, 0, PrinterState.OFFLINE),
    ],
)
def test_map_state(state: int, connect: int, expected_output: PrinterState) -> None:
    """Test the _map_state function."""
    assert _map_state(state, connect) == expected_output
