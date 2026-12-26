"""Tests for setting up the Moestuin integration."""

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.moestuin.climate import (
    CONF_CLIMATE,
    CONF_FIRST_FALL_FROST,
    CONF_LAST_SPRING_FROST,
    CONF_USDA_ZONE,
    CONTINENTAL,
    DESERT,
    HAWAII,
    PACIFIC_SOUTH,
    USDA_ZONES,
)
from custom_components.moestuin.const import (
    CONF_LANGUAGE,
    CONF_LOCATION,
    CONF_NOTIFY_SERVICE,
    CONF_WEATHER_ENTITY,
    DOMAIN,
)

from .conftest import WEATHER


async def test_config_flow_and_setup(hass: HomeAssistant, weather, notifications) -> None:
    """The user can set up the integration and the entities appear."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM

    schema = result["data_schema"].schema
    assert set(schema[CONF_CLIMATE].config["options"]) >= {DESERT, PACIFIC_SOUTH, HAWAII}
    assert schema[CONF_USDA_ZONE].config["options"] == list(USDA_ZONES)
    user_input = {
        CONF_LANGUAGE: "en",
        CONF_LOCATION: {CONF_LATITUDE: 44.98, CONF_LONGITUDE: -93.27},
        CONF_WEATHER_ENTITY: WEATHER,
        CONF_NOTIFY_SERVICE: "notify.phone",
        CONF_USDA_ZONE: "7b",
        CONF_LAST_SPRING_FROST: "06-01",
        CONF_FIRST_FALL_FROST: "09-20",
    }
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Home Garden"
    assert result["data"][CONF_LATITUDE] == 44.98
    assert result["data"][CONF_WEATHER_ENTITY] == WEATHER

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.state is ConfigEntryState.LOADED
    ids = hass.states.async_entity_ids()
    assert "calendar.moestuin_sowing_and_harvest_calendar" in ids
    assert "todo.moestuin_my_garden" in ids
    assert "sensor.moestuin_weather_today" in ids
    assert "binary_sensor.moestuin_night_frost" in ids
    assert "sensor.moestuin_harvest_this_month" in ids
    sensor_id = "sensor.moestuin_crop_database"
    attrs = hass.states.get(sensor_id).attributes
    assert attrs["climate"] == CONTINENTAL
    assert attrs["climate_source"] == "location"
    assert attrs["usda_zone"] == "7b"
    assert (attrs["last_spring_frost"], attrs["first_fall_frost"]) == ("06-01", "09-20")

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_WEATHER_ENTITY: WEATHER, CONF_CLIMATE: CONTINENTAL}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    attrs = hass.states.get(sensor_id).attributes
    assert attrs["usda_zone"] is None
    assert (attrs["last_spring_frost"], attrs["first_fall_frost"]) == ("05-07", "10-01")

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_only_one_instance(hass: HomeAssistant, entry) -> None:
    """A second setup is refused."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_change_language(hass: HomeAssistant, entry) -> None:
    """Changing the language in the options updates the crop names."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_LANGUAGE: "fr", CONF_WEATHER_ENTITY: WEATHER}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    state = hass.states.get("sensor.moestuin_crop_database")
    names = [crop["name"] for crop in state.attributes["crops"]]
    assert "Tomate" in names


@pytest.mark.parametrize("dates", [
    {CONF_LAST_SPRING_FROST: "6-01"},
    {CONF_LAST_SPRING_FROST: "02-30"},
    {CONF_FIRST_FALL_FROST: "05-01"},  # before the Midwest spring reference
    {CONF_LAST_SPRING_FROST: "06-01", CONF_FIRST_FALL_FROST: "05-31"},
])
async def test_options_reject_invalid_frost_dates(hass: HomeAssistant, entry, dates) -> None:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_WEATHER_ENTITY: WEATHER, CONF_CLIMATE: CONTINENTAL, **dates}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_frost_dates"}
    assert not entry.options

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_WEATHER_ENTITY: WEATHER, CONF_CLIMATE: DESERT,
                            CONF_FIRST_FALL_FROST: "05-01", CONF_USDA_ZONE: "13b"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    attrs = hass.states.get("sensor.moestuin_crop_database").attributes
    assert attrs["climate"] == DESERT
    assert attrs["usda_zone"] == "13b"
    assert attrs["first_fall_frost"] is None  # Extension tables do not use the override
