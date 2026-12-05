"""Sensor platform for creality_box_control."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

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

from .entity import CrealityBoxEntity

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime, time

    from creality_wifi_box_client.creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import CrealityBoxDataUpdateCoordinator
    from .data import CrealityBoxControlConfigEntry

STATE_OPTIONS = ["Offline", "Printing", "Stopping", "Suspending", "Idle"]
STATE_PRINTING = 1
STATE_STOPPING = 4
STATE_SUSPENDING = 5


def _clamp_duration(seconds: int | None) -> int | None:
    """Return non-negative duration seconds or None if unavailable."""
    if seconds is None:
        return None
    return max(0, seconds)


def _map_state(state: int, connect: int) -> str:
    """Map Creality Box numeric state and connect flags to a human-readable state."""
    # Pieced together from
    # https://github.com/CrealityOfficial/CrealityPrint/tree/release-v5.0.3/plugins/CrealityUI/CrealityUI/lanprinterqml
    if connect != 1:
        return "Offline"
    if state == STATE_PRINTING:
        return "Printing"
    if state == STATE_STOPPING:
        return "Stopping"
    if state == STATE_SUSPENDING:
        return "Suspending"
    return "Idle"


@dataclass(frozen=True, kw_only=True)
class CrealityBoxSensorEntityDescription(SensorEntityDescription):
    """A class that describes sensor entities."""

    value_fn: Callable[[BoxInfo], int | float | str | datetime | time | None]


ENTITY_DESCRIPTIONS: tuple[CrealityBoxSensorEntityDescription, ...] = (
    CrealityBoxSensorEntityDescription(
        key="wanip",
        name="IP Address",
        icon="mdi:ip-network",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda x: x.wanip,
    ),
    CrealityBoxSensorEntityDescription(
        key="state",
        name="Current State",
        icon="mdi:printer-3d",
        device_class=SensorDeviceClass.ENUM,
        options=STATE_OPTIONS,
        value_fn=lambda x: _map_state(x.state, x.connect),
    ),
    CrealityBoxSensorEntityDescription(
        key="print_job_time",
        name="Time Running",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda x: _clamp_duration(x.print_job_time),
    ),
    CrealityBoxSensorEntityDescription(
        key="print_left_time",
        name="Time Left",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda x: _clamp_duration(x.print_left_time),
    ),
    CrealityBoxSensorEntityDescription(
        key="print_name",
        name="Currently Printing",
        icon="mdi:file-document-outline",
        value_fn=lambda x: x.print_name,
    ),
    CrealityBoxSensorEntityDescription(
        key="nozzle_temp",
        name="Nozzle Temp",
        value_fn=lambda x: x.nozzle_temp,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    CrealityBoxSensorEntityDescription(
        key="bed_temp",
        name="Bed Temp",
        value_fn=lambda x: x.bed_temp,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    CrealityBoxSensorEntityDescription(
        key="print_progress",
        name="Job Percentage",
        icon="mdi:percent",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda x: x.print_progress,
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
            coordinator=entry.runtime_data.coordinator,
            entity_description=entity_description,
        )
        for entity_description in ENTITY_DESCRIPTIONS
    )


class CrealityBoxSensor(CrealityBoxEntity, SensorEntity):
    """creality_box_control Sensor class."""

    entity_description: CrealityBoxSensorEntityDescription

    def __init__(
        self,
        coordinator: CrealityBoxDataUpdateCoordinator,
        entity_description: CrealityBoxSensorEntityDescription,
    ) -> None:
        """Initialize the sensor class."""
        super().__init__(coordinator, entity_description)

    @property
    def native_value(self) -> int | float | str | datetime | time | None:
        """Return the native value of the sensor."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
