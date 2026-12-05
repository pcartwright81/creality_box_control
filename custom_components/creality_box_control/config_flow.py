"""Adds config flow for Creality Box."""

from __future__ import annotations

import asyncio
import ipaddress
import re
from typing import TYPE_CHECKING

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from creality_wifi_box_client import (
    ClientConnectionError,
    CrealityWifiBoxClient,
    InvalidResponseError,
    RequestTimeoutError,
)
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DEFAULT_PORT, DOMAIN, LOGGER, REQUEST_TIMEOUT_SECONDS

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo

_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$"
)


class InvalidHostError(ValueError):
    """Raised when the provided host is not a valid IP address or hostname."""


def _validate_host(raw_host: str) -> str:
    """Validate and normalize an IP address or RFC 1123 hostname."""
    host = raw_host.strip()
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        if not _HOSTNAME_RE.fullmatch(host):
            msg = f"Invalid IP address or hostname: {raw_host!r}"
            raise InvalidHostError(msg) from None
        return host


class CrealityBoxFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for Creality Box."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle a flow initialized by the user."""
        _errors: dict[str, str] = {}
        if user_input is not None:
            try:
                host = _validate_host(user_input[CONF_HOST])
                port = user_input[CONF_PORT]
                info = await self._async_validate_connection(host=host, port=port)
            except InvalidHostError:
                _errors["base"] = "invalid_host"
            except (
                ClientConnectionError,
                RequestTimeoutError,
                TimeoutError,
                OSError,
            ) as err:
                LOGGER.warning(
                    "Cannot connect to Creality Box at %s:%s: %s",
                    user_input[CONF_HOST],
                    user_input[CONF_PORT],
                    err,
                )
                _errors["base"] = "connection"
            except (InvalidResponseError, ValueError) as err:
                LOGGER.warning("Invalid response from Creality Box: %s", err)
                _errors["base"] = "invalid_response"
            except Exception:  # noqa: BLE001
                LOGGER.exception("Unexpected error connecting to Creality Box")
                _errors["base"] = "unknown"
            else:
                model = info.model.strip()
                unique_id = (
                    info.did_string.get_secret_value().strip() or f"{host}:{port}"
                )
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{model}@{host}",
                    data={CONF_HOST: host, CONF_PORT: port},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(  # pyright: ignore[reportArgumentType]
                {
                    vol.Required(
                        CONF_HOST,
                        default=(user_input or {}).get(CONF_HOST, vol.UNDEFINED),
                    ): cv.string,
                    vol.Required(
                        CONF_PORT,
                        default=(user_input or {}).get(CONF_PORT, DEFAULT_PORT),
                    ): cv.port,
                },
            ),
            errors=_errors,
            description_placeholders={
                "link": "https://github.com/pcartwright81/creality_box_control"
            },
        )

    async def _async_validate_connection(self, host: str, port: int) -> BoxInfo:
        """Validate input, test connection, and return BoxInfo."""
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
            raise ValueError(msg)
        return info
