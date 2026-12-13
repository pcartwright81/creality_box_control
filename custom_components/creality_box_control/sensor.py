"""Sensor platform for creality_box_control."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)

from .const import CONNECTED_STATE
from .entity import CrealityBoxEntity

if TYPE_CHECKING:
    from collections.abc import Callable

    from creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback
    from homeassistant.helpers.typing import StateType

    from .coordinator import CrealityBoxControlConfigEntry

STATE_PRINTING: Final = 1
STATE_STOPPING: Final = 4
STATE_SUSPENDING: Final = 5
MAX_PERCENTAGE: Final = 100


class PrinterState(StrEnum):
    """Human-readable states for the Creality Box printer."""

    OFFLINE = "Offline"
    PRINTING = "Printing"
    STOPPING = "Stopping"
    SUSPENDING = "Suspending"
    IDLE = "Idle"


STATE_OPTIONS: Final[tuple[str, ...]] = tuple(PrinterState)

_STATE_MAP: Final[dict[int, PrinterState]] = {
    STATE_PRINTING: PrinterState.PRINTING,
    STATE_STOPPING: PrinterState.STOPPING,
    STATE_SUSPENDING: PrinterState.SUSPENDING,
}


def _clamp_duration(seconds: int | None) -> int | None:
    """Return non-negative duration seconds or None if unavailable."""
    if seconds is None:
        return None
    return max(0, seconds)


def _clamp_percentage(value: int) -> int:
    """Clamp a percentage value to the valid 0-100 range."""
    return max(0, min(MAX_PERCENTAGE, value))


def _finite_float(value: float) -> float | None:
    """Return the float if finite, otherwise None."""
    return value if math.isfinite(value) else None


def _non_empty_str(value: str) -> str | None:
    """Return a stripped string or None if blank."""
    return value.strip() or None


def _map_state(state: int, connect: int) -> PrinterState:
    """Map Creality Box numeric state and connect flags to a human-readable state."""
    # Pieced together from
    # https://github.com/CrealityOfficial/CrealityPrint/tree/release-v5.0.3/plugins/CrealityUI/CrealityUI/lanprinterqml
    if connect != CONNECTED_STATE:
        return PrinterState.OFFLINE
    return _STATE_MAP.get(state, PrinterState.IDLE)


@dataclass(frozen=True, kw_only=True)
class CrealityBoxSensorEntityDescription(SensorEntityDescription):
    """A class that describes sensor entities."""

    value_fn: Callable[[BoxInfo], StateType]


ENTITY_DESCRIPTIONS: tuple[CrealityBoxSensorEntityDescription, ...] = (
    CrealityBoxSensorEntityDescription(
        key="wanip",
        translation_key="wanip",
        icon="mdi:ip-network",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda x: _non_empty_str(x.wanip),
    ),
    CrealityBoxSensorEntityDescription(
        key="state",
        translation_key="state",
        icon="mdi:printer-3d",
        device_class=SensorDeviceClass.ENUM,
        options=list(STATE_OPTIONS),
        value_fn=lambda x: _map_state(x.state, x.connect),
    ),
    CrealityBoxSensorEntityDescription(
        key="print_job_time",
        translation_key="print_job_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda x: _clamp_duration(x.print_job_time),
    ),
    CrealityBoxSensorEntityDescription(
        key="print_left_time",
        translation_key="print_left_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda x: _clamp_duration(x.print_left_time),
    ),
    CrealityBoxSensorEntityDescription(
        key="print_name",
        translation_key="print_name",
        icon="mdi:file-document-outline",
        value_fn=lambda x: _non_empty_str(x.print_name),
    ),
    CrealityBoxSensorEntityDescription(
        key="nozzle_temp",
        translation_key="nozzle_temp",
        value_fn=lambda x: _finite_float(x.nozzle_temp),
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    CrealityBoxSensorEntityDescription(
        key="bed_temp",
        translation_key="bed_temp",
        value_fn=lambda x: _finite_float(x.bed_temp),
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    CrealityBoxSensorEntityDescription(
        key="print_progress",
        translation_key="print_progress",
        icon="mdi:percent",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda x: _clamp_percentage(x.print_progress),
    ),
)


async def async_setup_entry(
    _: HomeAssistant,
    entry: CrealityBoxControlConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    async_add_entities(
        CrealityBoxSensor(
            coordinator=entry.runtime_data,
            entity_description=entity_description,
        )
        for entity_description in ENTITY_DESCRIPTIONS
    )


class CrealityBoxSensor(CrealityBoxEntity, SensorEntity):
    """creality_box_control Sensor class."""

    entity_description: CrealityBoxSensorEntityDescription

    @property
    def native_value(self) -> StateType:
        """Return the native value of the sensor."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
