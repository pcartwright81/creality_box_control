"""DataUpdateCoordinator for creality_box_control."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

from creality_wifi_box_client.creality_wifi_box_client import (
    BoxInfo,
    CrealityWifiBoxClient,
)
from creality_wifi_box_client.exceptions import CrealityWifiBoxError
from homeassistant.const import CONF_HOST
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, LOGGER, REQUEST_TIMEOUT_SECONDS

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from homeassistant.core import HomeAssistant

    from .data import CrealityBoxControlConfigEntry


class CrealityBoxDataUpdateCoordinator(DataUpdateCoordinator[BoxInfo]):
    """Class to manage fetching data from the API."""

    config_entry: CrealityBoxControlConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: CrealityBoxControlConfigEntry,
        client: CrealityWifiBoxClient,
    ) -> None:
        """Initialize."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=10),
        )
        self.client = client

    async def _async_update_data(self) -> BoxInfo:
        """Update data via library."""
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
                info = await self.client.get_info()
        except TimeoutError as err:
            msg = (
                "Timeout communicating with Creality Box at "
                f"{self.config_entry.data[CONF_HOST]}"
            )
            raise UpdateFailed(msg) from err
        except (CrealityWifiBoxError, OSError) as err:
            msg = f"Error communicating with Creality Box: {err}"
            raise UpdateFailed(msg) from err

        LOGGER.debug(
            "Polled Creality Box state=%s connect=%s", info.state, info.connect
        )
        return info

    async def async_execute_command(
        self,
        command_name: str,
        action: Callable[[CrealityWifiBoxClient], Awaitable[object]],
    ) -> None:
        """Execute a printer command with timeout and refresh state."""
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
                await action(self.client)
        except TimeoutError as err:
            msg = f"Timed out executing command '{command_name}'"
            raise HomeAssistantError(msg) from err
        except (CrealityWifiBoxError, OSError) as err:
            msg = f"Failed to execute command '{command_name}': {err}"
            raise HomeAssistantError(msg) from err

        await self.async_request_refresh()
