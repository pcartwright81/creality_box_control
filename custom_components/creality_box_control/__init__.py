"""
Custom integration to integrate creality_box_control with Home Assistant.

For more details about this integration, please refer to
https://github.com/pcartwright81/creality_box_control
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from creality_wifi_box_client import CrealityWifiBoxClient
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, REQUEST_TIMEOUT_SECONDS
from .coordinator import CrealityBoxControlConfigEntry, CrealityBoxDataUpdateCoordinator
from .helpers import validate_host

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

PLATFORMS: Final[tuple[Platform, ...]] = (
    Platform.BUTTON,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
)


# https://developers.home-assistant.io/docs/config_entries_index/#setting-up-an-entry
async def async_setup_entry(
    hass: HomeAssistant,
    entry: CrealityBoxControlConfigEntry,
) -> bool:
    """Set up this integration using UI."""
    try:
        host = validate_host(str(entry.data[CONF_HOST]))
        port = entry.data[CONF_PORT]
        client = CrealityWifiBoxClient(
            box_ip=host,
            box_port=port,
            timeout=REQUEST_TIMEOUT_SECONDS,
            session=async_get_clientsession(hass),
        )
    except (KeyError, TypeError, ValueError) as err:
        msg = f"Invalid configuration for Creality Box entry {entry.entry_id}: {err}"
        raise ConfigEntryError(
            msg,
            translation_domain=DOMAIN,
            translation_key="invalid_config",
        ) from err

    coordinator = CrealityBoxDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )

    # https://developers.home-assistant.io/docs/integration_fetching_data#coordinated-single-api-poll-for-data-for-all-entities
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: CrealityBoxControlConfigEntry,
) -> bool:
    """Handle removal of an entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
