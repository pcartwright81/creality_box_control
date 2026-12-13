"""Adds config flow for Creality Box."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from creality_wifi_box_client import (
    CrealityWifiBoxClient,
    CrealityWifiBoxError,
    InvalidResponseError,
)
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    DEFAULT_PORT,
    DOCUMENTATION_URL,
    DOMAIN,
    LOGGER,
    REQUEST_TIMEOUT_SECONDS,
)
from .helpers import (
    InvalidHostError,
    derive_did_identifier,
    format_host_port,
    validate_host,
)

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo

USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): cv.string,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): cv.port,
    }
)


class CrealityBoxFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for Creality Box."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle a flow initialized by the user."""
        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._async_validate_user_input(user_input, errors)
            if result is not None:
                host, port, info = result
                model = info.model.strip()
                unique_id = derive_did_identifier(info.did_string) or format_host_port(
                    host, port
                )
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{model}@{host}",
                    data={CONF_HOST: host, CONF_PORT: port},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                USER_DATA_SCHEMA,  # pyright: ignore[reportArgumentType]
                user_input,
            ),
            errors=errors,
            description_placeholders={"link": DOCUMENTATION_URL},
        )

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle reconfiguration of an existing Creality Box entry."""
        reconfigure_entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._async_validate_user_input(user_input, errors)
            if result is not None:
                host, port, info = result
                model = info.model.strip()
                did_id = derive_did_identifier(info.did_string)
                raw_did = info.did_string.get_secret_value().strip()
                if did_id and reconfigure_entry.unique_id != raw_did:
                    await self.async_set_unique_id(did_id)
                    self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    title=f"{model}@{host}",
                    data_updates={CONF_HOST: host, CONF_PORT: port},
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                USER_DATA_SCHEMA,  # pyright: ignore[reportArgumentType]
                user_input or reconfigure_entry.data,
            ),
            errors=errors,
        )

    async def _async_validate_user_input(
        self,
        user_input: dict[str, Any],
        errors: dict[str, str],
    ) -> tuple[str, int, BoxInfo] | None:
        """Validate user input, check duplicates, and test box connectivity."""
        try:
            host = validate_host(user_input[CONF_HOST])
        except InvalidHostError:
            errors["base"] = "invalid_host"
            return None

        port: int = user_input[CONF_PORT]
        self._async_abort_entries_match({CONF_HOST: host, CONF_PORT: port})

        try:
            info = await self._async_validate_connection(host=host, port=port)
        except InvalidResponseError as err:
            LOGGER.warning(
                "Invalid response from Creality Box at %s:%s: %s",
                host,
                port,
                err,
            )
            errors["base"] = "invalid_response"
        except (CrealityWifiBoxError, TimeoutError, OSError) as err:
            LOGGER.warning(
                "Cannot connect to Creality Box at %s:%s: %s",
                host,
                port,
                err,
            )
            errors["base"] = "connection"
        except Exception:  # noqa: BLE001
            LOGGER.exception("Unexpected error connecting to Creality Box")
            errors["base"] = "unknown"
        else:
            return host, port, info
        return None

    async def _async_validate_connection(self, host: str, port: int) -> BoxInfo:
        """Test connection to the Creality Box and return BoxInfo."""
        client = CrealityWifiBoxClient(
            box_ip=host,
            box_port=port,
            timeout=REQUEST_TIMEOUT_SECONDS,
            session=async_get_clientsession(self.hass),
        )
        async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
            info = await client.get_info()
        if not (info.model or "").strip():
            msg = "Model was blank."
            raise InvalidResponseError(msg)
        return info
