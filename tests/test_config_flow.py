"""Tests for the config flow."""

from __future__ import annotations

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
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.loader import Integration
from pydantic import SecretStr
from pytest_homeassistant.common import MockConfigEntry

from custom_components.creality_box_control.config_flow import (
    CrealityBoxFlowHandler,
)
from custom_components.creality_box_control.const import DOMAIN, REQUEST_TIMEOUT_SECONDS
from custom_components.creality_box_control.helpers import derive_did_identifier
from tests import TEST_HOST, TEST_MODEL, TEST_PORT

if TYPE_CHECKING:
    from collections.abc import Generator

    from creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant

ALT_HOST = "192.168.1.99"
ALT_PORT = 82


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
            "version": "0.1.0",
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


async def test_show_form(hass: HomeAssistant) -> None:
    """Test showing the user configuration form."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"


async def test_create_entry_and_duplicate_checks(
    hass: HomeAssistant, mock_box_info: BoxInfo
) -> None:
    """Test entry creation hashes DID and rejects duplicate host:port and DID."""
    client = _patch_client(get_info_return=mock_box_info)
    mock_session = MagicMock()
    expected_uid = derive_did_identifier(mock_box_info.did_string)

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
            context={"source": SOURCE_USER},
            data={CONF_HOST: f" {TEST_HOST} ", CONF_PORT: TEST_PORT},
        )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["title"] == f"{TEST_MODEL}@{TEST_HOST}"
        assert result["data"] == {CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT}
        assert result["result"].unique_id == expected_uid
        assert mock_box_info.did_string.get_secret_value() not in expected_uid
        mock_client_cls.assert_called_once_with(
            box_ip=TEST_HOST,
            box_port=TEST_PORT,
            timeout=REQUEST_TIMEOUT_SECONDS,
            session=mock_session,
        )

        # Duplicate host:port aborts immediately without a network call.
        duplicate_host = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_USER},
            data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        )
        assert duplicate_host["type"] == FlowResultType.ABORT
        assert duplicate_host["reason"] == "already_configured"
        assert client.get_info.await_count == 1

        # Same device reached via a different IP aborts by unique_id.
        duplicate_did = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_USER},
            data={CONF_HOST: ALT_HOST, CONF_PORT: TEST_PORT},
        )
        expected_network_calls = 2
        assert duplicate_did["type"] == FlowResultType.ABORT
        assert duplicate_did["reason"] == "already_configured"
        assert client.get_info.await_count == expected_network_calls


async def test_create_entry_blank_did_falls_back_to_host_port(
    hass: HomeAssistant, mock_box_info: BoxInfo
) -> None:
    """Test fallback unique_id formats IPv6 host:port when DID is blank."""
    info = mock_box_info.model_copy(update={"did_string": SecretStr("   ")})
    client = _patch_client(get_info_return=info)

    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_USER},
            data={CONF_HOST: "2001:0db8::1", CONF_PORT: TEST_PORT},
        )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == f"[2001:db8::1]:{TEST_PORT}"


async def test_invalid_host_form_error(hass: HomeAssistant) -> None:
    """Test invalid host surfaces invalid_host error without connecting."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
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
            context={"source": SOURCE_USER},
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
            context={"source": SOURCE_USER},
            data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_response"}


async def test_reconfigure_success(hass: HomeAssistant, mock_box_info: BoxInfo) -> None:
    """Test reconfiguring an existing entry updates host, port, and title."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=f"{TEST_MODEL}@{TEST_HOST}",
        data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        unique_id=derive_did_identifier(mock_box_info.did_string),
    )
    entry.add_to_hass(hass)

    init_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "reconfigure"

    client = _patch_client(get_info_return=mock_box_info)
    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        result = await hass.config_entries.flow.async_configure(
            init_result["flow_id"],
            {CONF_HOST: ALT_HOST, CONF_PORT: ALT_PORT},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {CONF_HOST: ALT_HOST, CONF_PORT: ALT_PORT}
    assert entry.title == f"{TEST_MODEL}@{ALT_HOST}"


async def test_reconfigure_legacy_raw_did_succeeds(
    hass: HomeAssistant, mock_box_info: BoxInfo
) -> None:
    """Test reconfiguring a legacy entry with an unhashed DID unique_id succeeds."""
    raw_did = mock_box_info.did_string.get_secret_value()
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=f"{TEST_MODEL}@{TEST_HOST}",
        data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        unique_id=raw_did,
    )
    entry.add_to_hass(hass)

    client = _patch_client(get_info_return=mock_box_info)
    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
            data={CONF_HOST: ALT_HOST, CONF_PORT: TEST_PORT},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.unique_id == raw_did
    assert entry.data == {CONF_HOST: ALT_HOST, CONF_PORT: TEST_PORT}


async def test_reconfigure_blank_did_succeeds(
    hass: HomeAssistant, mock_box_info: BoxInfo
) -> None:
    """Test reconfiguring an entry whose device reports a blank DID."""
    info = mock_box_info.model_copy(update={"did_string": SecretStr("")})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=f"{TEST_MODEL}@{TEST_HOST}",
        data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        unique_id=f"{TEST_HOST}:{TEST_PORT}",
    )
    entry.add_to_hass(hass)

    client = _patch_client(get_info_return=info)
    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
            data={CONF_HOST: ALT_HOST, CONF_PORT: ALT_PORT},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {CONF_HOST: ALT_HOST, CONF_PORT: ALT_PORT}


async def test_reconfigure_unique_id_mismatch_aborts(
    hass: HomeAssistant, mock_box_info: BoxInfo
) -> None:
    """Test reconfiguring to a different Creality Box aborts with mismatch."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=f"{TEST_MODEL}@{TEST_HOST}",
        data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        unique_id="different_device_id",
    )
    entry.add_to_hass(hass)

    client = _patch_client(get_info_return=mock_box_info)
    with patch(
        "custom_components.creality_box_control.config_flow.CrealityWifiBoxClient",
        return_value=client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
            data={CONF_HOST: ALT_HOST, CONF_PORT: TEST_PORT},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert entry.data == {CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT}


async def test_reconfigure_error_returns_form(hass: HomeAssistant) -> None:
    """Test reconfigure shows validation errors on the reconfigure form."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=f"{TEST_MODEL}@{TEST_HOST}",
        data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        unique_id="some_uid",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
        data={CONF_HOST: "0.0.0.0", CONF_PORT: TEST_PORT},  # noqa: S104
    )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    assert result["errors"] == {"base": "invalid_host"}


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
        with pytest.raises(InvalidResponseError, match=r"Model was blank\."):
            await handler._async_validate_connection(TEST_HOST, TEST_PORT)  # noqa: SLF001
