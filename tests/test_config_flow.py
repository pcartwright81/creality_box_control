"""Tests for the config flow."""

import pathlib
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from creality_wifi_box_client import (
    ClientConnectionError,
    HttpResponseError,
    InvalidResponseError,
    RequestTimeoutError,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.loader import Integration
from pydantic import SecretStr

from custom_components.creality_box_control.config_flow import (
    CrealityBoxFlowHandler,
    InvalidHostError,
    _validate_host,
)
from custom_components.creality_box_control.const import DOMAIN, REQUEST_TIMEOUT_SECONDS
from tests import TEST_HOST, TEST_MODEL, TEST_PORT

if TYPE_CHECKING:
    from collections.abc import Generator

    from creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant


@pytest.fixture(autouse=True)
def bypass_custom_component_scan(hass: HomeAssistant) -> Generator[None]:
    """Manually register our integration and prevent background entry setup."""
    component_path = (
        pathlib.Path(__file__).parent.parent
        / "custom_components"
        / "creality_box_control"
    )

    integration = Integration(
        hass=hass,
        pkg_path=f"custom_components.{DOMAIN}",
        file_path=component_path,
        manifest={
            "domain": DOMAIN,
            "name": "Creality Box Control",
            "version": "0.0.1",
            "config_flow": True,
            "documentation": "https://www.example.com",
            "requirements": [],
            "dependencies": [],
            "codeowners": [],
        },
    )

    with (
        patch(
            "homeassistant.loader.async_get_custom_components",
            return_value={DOMAIN: integration},
        ),
        patch(
            "custom_components.creality_box_control.async_setup_entry",
            return_value=True,
        ),
    ):
        yield


def _patch_client(
    get_info_return: object = None,
    get_info_side_effect: Exception | None = None,
) -> AsyncMock:
    """Create a mock CrealityWifiBoxClient."""
    client = AsyncMock()
    if get_info_side_effect is not None:
        client.get_info.side_effect = get_info_side_effect
    else:
        client.get_info.return_value = get_info_return
    return client


@pytest.mark.parametrize(
    ("raw_host", "expected"),
    [
        ("192.168.1.50", "192.168.1.50"),
        ("  192.168.1.50  ", "192.168.1.50"),
        ("creality-box.local", "creality-box.local"),
        ("printer01", "printer01"),
    ],
)
def test_validate_host_valid(raw_host: str, expected: str) -> None:
    """Test valid IP addresses and hostnames."""
    assert _validate_host(raw_host) == expected


@pytest.mark.parametrize(
    "raw_host",
    [
        "",
        "   ",
        "http://192.168.1.50",
        "192.168.1.50/admin",
        "user@192.168.1.50",
        "-badhost",
        "bad host",
    ],
)
def test_validate_host_invalid(raw_host: str) -> None:
    """Test invalid host strings raise InvalidHostError."""
    with pytest.raises(InvalidHostError):
        _validate_host(raw_host)


async def test_show_form(hass: HomeAssistant) -> None:
    """Test showing the form."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"


async def test_create_entry(hass: HomeAssistant, mock_box_info: BoxInfo) -> None:
    """Test creating an entry and rejecting duplicate configuration."""
    client = _patch_client(get_info_return=mock_box_info)
    mock_session = MagicMock()

    with (
        patch(
            "custom_components.creality_box_control.config_flow.async_get_clientsession",
            return_value=mock_session,
        ),
        patch(
            "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
            return_value=client,
        ) as mock_client_cls,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "user"},
            data={CONF_HOST: f" {TEST_HOST} ", CONF_PORT: TEST_PORT},
        )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["title"] == f"{TEST_MODEL}@{TEST_HOST}"
        assert result["data"] == {CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT}
        assert result["result"].unique_id == mock_box_info.did_string.get_secret_value()
        mock_client_cls.assert_called_once_with(
            box_ip=TEST_HOST,
            box_port=TEST_PORT,
            timeout=REQUEST_TIMEOUT_SECONDS,
            session=mock_session,
        )

        duplicate = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "user"},
            data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        )
        assert duplicate["type"] == FlowResultType.ABORT
        assert duplicate["reason"] == "already_configured"


async def test_create_entry_blank_did_falls_back_to_host_port(
    hass: HomeAssistant, mock_box_info: BoxInfo
) -> None:
    """Test fallback unique_id when SecretStr did_string is empty."""
    info = mock_box_info.model_copy(update={"did_string": SecretStr("   ")})
    client = _patch_client(get_info_return=info)

    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "user"},
            data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == f"{TEST_HOST}:{TEST_PORT}"


async def test_invalid_host_form_error(hass: HomeAssistant) -> None:
    """Test invalid host surfaces invalid_host error without connecting."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "user"},
        data={CONF_HOST: "http://192.168.1.50/bad", CONF_PORT: TEST_PORT},
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_host"}


@pytest.mark.parametrize(
    ("exc", "expected_error"),
    [
        (ClientConnectionError("refused"), "connection"),
        (HttpResponseError(500, "server error"), "connection"),
        (RequestTimeoutError("timeout"), "connection"),
        (TimeoutError("timeout"), "connection"),
        (OSError("network down"), "connection"),
        (InvalidResponseError("bad json"), "invalid_response"),
        (RuntimeError("unexpected"), "unknown"),
    ],
)
async def test_connection_and_unexpected_errors(
    hass: HomeAssistant, exc: Exception, expected_error: str
) -> None:
    """Test error classification during user step."""
    client = _patch_client(get_info_side_effect=exc)

    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "user"},
            data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": expected_error}


async def test_blank_model(hass: HomeAssistant) -> None:
    """Test handling a blank model."""
    client = _patch_client(get_info_return=MagicMock(model="   "))

    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "user"},
            data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_response"}


async def test_validate_connection_success(
    hass: HomeAssistant, mock_box_info: BoxInfo
) -> None:
    """Test successful credential validation."""
    client = _patch_client(get_info_return=mock_box_info)
    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        handler = CrealityBoxFlowHandler()
        handler.hass = hass
        result = await handler._async_validate_connection(TEST_HOST, TEST_PORT)  # noqa: SLF001
        assert result == mock_box_info
        client.get_info.assert_awaited_once()


async def test_validate_connection_blank_model_raises(hass: HomeAssistant) -> None:
    """Test failed validation when model is blank or None."""
    client = _patch_client(get_info_return=MagicMock(model=None))
    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        handler = CrealityBoxFlowHandler()
        handler.hass = hass
        with pytest.raises(ValueError, match=r"Model was blank\."):
            await handler._async_validate_connection(TEST_HOST, TEST_PORT)  # noqa: SLF001
