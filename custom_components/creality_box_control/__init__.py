"""
Custom integration to integrate creality_box_control with Home Assistant.

For more details about this integration, please refer to
https://github.com/pcartwright81/creality_box_control
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from creality_wifi_box_client.creality_wifi_box_client import CrealityWifiBoxClient
from homeassistant.const import CONF_HOST, CONF_PORT, Platform

from .const import REQUEST_TIMEOUT_SECONDS
from .coordinator import CrealityBoxDataUpdateCoordinator
from .data import CrealityBoxData

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import CrealityBoxControlConfigEntry

PLATFORMS: list[Platform] = [
    Platform.BUTTON,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]


# https://developers.home-assistant.io/docs/config_entries_index/#setting-up-an-entry
async def async_setup_entry(
    hass: HomeAssistant,
    entry: CrealityBoxControlConfigEntry,
) -> bool:
    """Set up this integration using UI."""
    client = CrealityWifiBoxClient(
        box_ip=entry.data[CONF_HOST],
        box_port=entry.data[CONF_PORT],
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    coordinator = CrealityBoxDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )
    entry.runtime_data = CrealityBoxData(
        client=client,
        coordinator=coordinator,
    )

    # https://developers.home-assistant.io/docs/integration_fetching_data#coordinated-single-api-poll-for-data-for-all-entities
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await client.close()
        raise

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: CrealityBoxControlConfigEntry,
) -> bool:
    """Handle removal of an entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.client.close()
    return unload_ok


async def async_reload_entry(
    hass: HomeAssistant,
    entry: CrealityBoxControlConfigEntry,
) -> None:
    """Reload config entry."""
    await hass.config_entries.async_reload(entry.entry_id)
