"""Tests for the base entity."""

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from homeassistant.const import CONF_HOST
from homeassistant.helpers.entity import EntityDescription
from pydantic import SecretStr

from custom_components.creality_box_control.const import DOMAIN
from custom_components.creality_box_control.entity import CrealityBoxEntity
from tests import TEST_CONFIG_ENTRY_ID, TEST_HOST, TEST_MODEL, TEST_TITLE

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo


@pytest.fixture
def coordinator(mock_box_info: BoxInfo) -> MagicMock:
    """Mock the coordinator."""
    return MagicMock(
        data=mock_box_info,
        config_entry=MagicMock(
            data={CONF_HOST: TEST_HOST},
            entry_id=TEST_CONFIG_ENTRY_ID,
            unique_id=mock_box_info.did_string.get_secret_value(),
            title=TEST_TITLE,
            domain=DOMAIN,
        ),
    )


async def test_entity(coordinator: MagicMock, mock_box_info: BoxInfo) -> None:
    """Test the entity device_info and unique_id unwrap SecretStr did_string."""
    entity_description = EntityDescription(key="test_key", name="Test Name")
    entity = CrealityBoxEntity(coordinator=coordinator, description=entity_description)

    did_value = mock_box_info.did_string.get_secret_value()
    expected_unique_id = f"{did_value}_{entity_description.key}".lower()

    assert entity.unique_id == expected_unique_id
    assert entity.device_info is not None
    assert entity.device_info["identifiers"] == {(DOMAIN, did_value)}
    assert entity.device_info["name"] == TEST_TITLE
    assert entity.device_info["model"] == TEST_MODEL
    assert entity.device_info["sw_version"] == mock_box_info.box_version


async def test_entity_attributes(coordinator: MagicMock) -> None:
    """Test the entity attributes do not shadow description icons."""
    entity_description = EntityDescription(
        key="test_key", name="Test Name", icon="mdi:test-tube"
    )
    entity = CrealityBoxEntity(coordinator=coordinator, description=entity_description)

    assert entity.icon == "mdi:test-tube"
    assert entity.has_entity_name is True


async def test_entity_fallback_when_data_none() -> None:
    """Test fallback to config_entry entry_id when coordinator.data is None."""
    coordinator = MagicMock(
        data=None,
        config_entry=MagicMock(
            entry_id=TEST_CONFIG_ENTRY_ID,
            unique_id=None,
            title=TEST_TITLE,
            domain=DOMAIN,
        ),
    )
    entity_description = EntityDescription(key="test_key", name="Test Name")
    entity = CrealityBoxEntity(coordinator=coordinator, description=entity_description)

    assert entity.unique_id == f"{TEST_CONFIG_ENTRY_ID}_test_key".lower()
    assert entity.device_info is not None
    assert entity.device_info["identifiers"] == {(DOMAIN, TEST_CONFIG_ENTRY_ID)}
    assert entity.device_info["model"] is None
    assert entity.device_info["sw_version"] is None


async def test_entity_fallback_when_did_string_blank(mock_box_info: BoxInfo) -> None:
    """Test fallback to config_entry unique_id when SecretStr did_string is blank."""
    coordinator = MagicMock(
        data=mock_box_info.model_copy(update={"did_string": SecretStr("   ")}),
        config_entry=MagicMock(
            entry_id=TEST_CONFIG_ENTRY_ID,
            unique_id="fallback_uid",
            title=TEST_TITLE,
            domain=DOMAIN,
        ),
    )
    entity_description = EntityDescription(key="test_key", name="Test Name")
    entity = CrealityBoxEntity(coordinator=coordinator, description=entity_description)

    assert entity.unique_id == "fallback_uid_test_key"
    assert entity.device_info is not None
    assert entity.device_info["identifiers"] == {(DOMAIN, "fallback_uid")}
