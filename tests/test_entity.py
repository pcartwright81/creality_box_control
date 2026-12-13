"""Tests for the base entity."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

from homeassistant.helpers.entity import EntityDescription
from pydantic import SecretStr

from custom_components.creality_box_control.const import DOMAIN
from custom_components.creality_box_control.entity import CrealityBoxEntity
from custom_components.creality_box_control.helpers import derive_did_identifier
from tests import TEST_CONFIG_ENTRY_ID, TEST_MODEL, TEST_TITLE

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo


async def test_entity_prefers_config_entry_unique_id(
    coordinator: MagicMock, mock_box_info: BoxInfo
) -> None:
    """Test entity uses immutable config_entry.unique_id over transient data DID."""
    coordinator.config_entry.unique_id = "stable_entry_uid"
    entity_description = EntityDescription(key="test_key", name="Test Name")
    entity = CrealityBoxEntity(
        coordinator=coordinator, entity_description=entity_description
    )

    assert entity.unique_id == "stable_entry_uid_test_key"
    assert entity.device_info is not None
    assert entity.device_info["identifiers"] == {(DOMAIN, "stable_entry_uid")}
    assert entity.device_info["name"] == TEST_TITLE
    assert entity.device_info["model"] == TEST_MODEL
    assert entity.device_info["sw_version"] == mock_box_info.box_version


async def test_entity_attributes(coordinator: MagicMock) -> None:
    """Test the entity attributes do not shadow description icons."""
    entity_description = EntityDescription(
        key="test_key", name="Test Name", icon="mdi:test-tube"
    )
    entity = CrealityBoxEntity(
        coordinator=coordinator, entity_description=entity_description
    )

    assert entity.icon == "mdi:test-tube"
    assert entity.has_entity_name is True


async def test_entity_fallback_to_hashed_did_when_unique_id_none(
    mock_box_info: BoxInfo,
) -> None:
    """Test fallback to hashed DID when config_entry.unique_id is None."""
    coordinator = MagicMock(
        data=mock_box_info,
        config_entry=MagicMock(
            entry_id=TEST_CONFIG_ENTRY_ID,
            unique_id=None,
            title=TEST_TITLE,
            domain=DOMAIN,
        ),
    )
    entity_description = EntityDescription(key="test_key", name="Test Name")
    entity = CrealityBoxEntity(
        coordinator=coordinator, entity_description=entity_description
    )

    expected_did = derive_did_identifier(mock_box_info.did_string)
    assert entity.unique_id == f"{expected_did}_test_key"
    assert mock_box_info.did_string.get_secret_value() not in (entity.unique_id or "")
    assert entity.device_info is not None
    assert entity.device_info["identifiers"] == {(DOMAIN, expected_did)}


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
    entity = CrealityBoxEntity(
        coordinator=coordinator, entity_description=entity_description
    )

    assert entity.unique_id == f"{TEST_CONFIG_ENTRY_ID}_test_key".lower()
    assert entity.device_info is not None
    assert entity.device_info["identifiers"] == {(DOMAIN, TEST_CONFIG_ENTRY_ID)}
    assert entity.device_info["model"] is None
    assert entity.device_info["sw_version"] is None


async def test_entity_blank_metadata_and_did_fallback(mock_box_info: BoxInfo) -> None:
    """Test blank model/box_version become None and blank DID falls back to entry_id."""
    coordinator = MagicMock(
        data=mock_box_info.model_copy(
            update={
                "did_string": SecretStr("   "),
                "model": "   ",
                "box_version": "",
            }
        ),
        config_entry=MagicMock(
            entry_id=TEST_CONFIG_ENTRY_ID,
            unique_id=None,
            title=TEST_TITLE,
            domain=DOMAIN,
        ),
    )
    entity_description = EntityDescription(key="test_key", name="Test Name")
    entity = CrealityBoxEntity(
        coordinator=coordinator, entity_description=entity_description
    )

    assert entity.unique_id == f"{TEST_CONFIG_ENTRY_ID}_test_key"
    assert entity.device_info is not None
    assert entity.device_info["identifiers"] == {(DOMAIN, TEST_CONFIG_ENTRY_ID)}
    assert entity.device_info["model"] is None
    assert entity.device_info["sw_version"] is None
