"""DataUpdateCoordinator for creality_box_control."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from creality_wifi_box_client import (
    BoxInfo,
    CrealityWifiBoxClient,
    CrealityWifiBoxError,
    RequestTimeoutError,
)
from homeassistant.const import CONF_HOST
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DEFAULT_SCAN_INTERVAL, DOMAIN, LOGGER, REQUEST_TIMEOUT_SECONDS

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

type CrealityBoxControlConfigEntry = ConfigEntry[CrealityBoxDataUpdateCoordinator]


class CrealityBoxDataUpdateCoordinator(DataUpdateCoordinator[BoxInfo]):
    """Class to manage fetching data from and sending commands to the API."""

    config_entry: CrealityBoxControlConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: CrealityBoxControlConfigEntry,
        client: CrealityWifiBoxClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=DEFAULT_SCAN_INTERVAL,
            always_update=False,
        )
        self.client = client
        self._command_lock = asyncio.Lock()

    async def _async_update_data(self) -> BoxInfo:
        """Update data via library."""
        host = str(self.config_entry.data[CONF_HOST])
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
                info = await self.client.get_info()
        except (TimeoutError, RequestTimeoutError) as err:
            msg = f"Timeout communicating with Creality Box at {host}"
            raise UpdateFailed(
                msg,
                translation_domain=DOMAIN,
                translation_key="update_timeout",
                translation_placeholders={"host": host},
            ) from err
        except (CrealityWifiBoxError, OSError) as err:
            msg = f"Error communicating with Creality Box: {err}"
            raise UpdateFailed(
                msg,
                translation_domain=DOMAIN,
                translation_key="update_error",
                translation_placeholders={"error": str(err)},
            ) from err

        LOGGER.debug(
            "Polled Creality Box state=%s connect=%s", info.state, info.connect
        )
        return info

    async def async_execute_command(
        self,
        command_name: str,
        action: Callable[[CrealityWifiBoxClient], Awaitable[None]],
    ) -> None:
        """Execute a printer command sequentially with timeout and refresh state."""
        async with self._command_lock:
            try:
                async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
                    await action(self.client)
            except (TimeoutError, RequestTimeoutError) as err:
                msg = f"Timed out executing command '{command_name}'"
                raise HomeAssistantError(
                    msg,
                    translation_domain=DOMAIN,
                    translation_key="command_timeout",
                    translation_placeholders={"command": command_name},
                ) from err
            except (CrealityWifiBoxError, OSError) as err:
                msg = f"Failed to execute command '{command_name}': {err}"
                raise HomeAssistantError(
                    msg,
                    translation_domain=DOMAIN,
                    translation_key="command_error",
                    translation_placeholders={
                        "command": command_name,
                        "error": str(err),
                    },
                ) from err

        await self.async_request_refresh()
