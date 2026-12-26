"""U.S. region selection and source-based planting schedules."""

from datetime import date

import pytest

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant

from custom_components.moestuin.calendar import month_events
from custom_components.moestuin.climate import (
    CONF_CLIMATE,
    CONF_FIRST_FALL_FROST,
    CONF_LAST_SPRING_FROST,
    CONF_USDA_ZONE,
    CONTINENTAL,
    COOL,
    DEFAULT_REGION,
    DESERT,
    HAWAII,
    MILD,
    NORDIC,
    PACIFIC_SOUTH,
    TEMPERATE,
    TROPICAL,
    WARM,
    ZONES,
    PlantingClimate,
    detect_zone,
    feed_season,
    parse_frost_date,
    pest_months,
    valid_frost_dates,
    water_season,
    zone_for,
)
from custom_components.moestuin.const import ACTIONS
from custom_components.moestuin.coordinator import parse_forecast
from custom_components.moestuin.crops import CropDatabase
from custom_components.moestuin.garden import outdoor_months
from custom_components.moestuin.tips import Tips
from custom_components.moestuin.us_schedule import planting_months


@pytest.fixture(scope="module")
def databases():
    return {region: CropDatabase.load(zone=region) for region in ZONES}


@pytest.mark.parametrize(
    ("place", "region"),
    [
        ((40.71, -74.0, 10), CONTINENTAL),  # New York
        ((47.61, -122.33, 30), TEMPERATE),  # Seattle
        ((39.74, -104.99, 1600), COOL),  # Denver
        ((39.60, -106.00, 2770), NORDIC),  # high country west of Denver
        ((35.23, -80.84, 230), MILD),  # Charlotte
        ((29.76, -95.37, 15), WARM),  # Houston
        ((25.76, -80.19, None), TROPICAL),  # Miami
        ((33.45, -112.07, None), DESERT),  # Phoenix
        ((32.72, -117.16, None), PACIFIC_SOUTH),  # San Diego
        ((64.84, -147.72, None), NORDIC),  # Fairbanks
        ((21.31, -157.86, None), HAWAII),  # Honolulu
        ((43.65, -79.38, None), None),  # Toronto (across a Great Lake)
        ((49.28, -123.12, None), None),  # Vancouver (near Seattle)
        ((32.51, -117.04, None), None),  # Tijuana (near San Diego)
        ((52.37, 4.90, None), None),  # Amsterdam
        ((None, None, None), None),
    ],
)
def test_us_location_selection(place, region):
    assert zone_for(*place) == region


@pytest.mark.parametrize(
    ("region", "crop", "action", "months"),
    [
        (TEMPERATE, "tomato", "plant_out", (4,)),
        (CONTINENTAL, "tomato", "plant_out", (5, 6)),
        (NORDIC, "tomato", "plant_out", (6,)),
        (TROPICAL, "tomato", "plant_out", (1, 2, 8, 9, 10, 11, 12)),
        (TROPICAL, "pumpkin", "sow_outdoors", (8,)),
        (WARM, "tomato", "plant_out", (1, 2, 8, 9)),
        (DESERT, "tomato", "plant_out", (2, 3, 7, 8)),
        (PACIFIC_SOUTH, "tomato", "plant_out", (3, 4, 5, 6, 7)),
        (HAWAII, "tomato", "plant_out", (1, 2, 3, 4, 5, 9, 10, 11, 12)),
        (HAWAII, "carrot", "sow_outdoors", tuple(range(1, 13))),
    ],
)
def test_calendar_uses_us_reference_windows(databases, region, crop, action, months):
    assert databases[region].get(crop).months(action) == months


def test_legacy_months_do_not_place_actions_and_unsupported_crops_are_not_guessed():
    climate = PlantingClimate(TEMPERATE)
    assert planting_months({"plant_out": [1]}, "tomato", climate) == {"plant_out": (4,)}
    assert planting_months({"plant_out": [12]}, "tomato", climate) == {"plant_out": (4,)}
    assert planting_months({"plant_out": [3]}, "akebia", climate) == {"plant_out": ()}
    assert planting_months({"sow_indoors": [3]}, "alfalfa", climate)["sow_indoors"] == tuple(range(1, 13))


def test_frost_window_checks_spacing_and_uses_both_dates():
    assert parse_frost_date("02-29") == date(2024, 2, 29)
    assert not valid_frost_dates("2027-04-01", "10-01")
    assert not valid_frost_dates("4-1", "10-01")
    assert not valid_frost_dates("04-31", "10-01")
    assert not valid_frost_dates("10-05", "10-05")
    assert not valid_frost_dates(None, "03-01", CONTINENTAL)  # check effective default spring too
    assert valid_frost_dates("06-01", "09-15", CONTINENTAL)
    before = PlantingClimate(CONTINENTAL)
    local = PlantingClimate(CONTINENTAL, last_spring_frost=parse_frost_date("04-01"), first_fall_frost=parse_frost_date("11-10"))
    methods = {"sow_indoors": [7], "plant_out": [7], "harvest": [7]}
    assert planting_months(methods, "tomato", before)["plant_out"] == (5, 6)
    assert planting_months(methods, "tomato", local)["plant_out"] == (4,)
    assert planting_months({"plant_out": [7]}, "garlic", before)["plant_out"] == (9, 10)
    assert planting_months({"plant_out": [7]}, "garlic", local)["plant_out"] == (11,)
    assert 10 in planting_months({"sow_outdoors": [5]}, "radish", local)["sow_outdoors"]
    very_short = PlantingClimate(CONTINENTAL, last_spring_frost=parse_frost_date("06-01"), first_fall_frost=parse_frost_date("06-18"))
    assert planting_months(methods, "tomato", very_short) == {action: () for action in methods}


def test_hardiness_is_not_an_annual_planting_date_and_warm_regions_use_tables():
    methods = {"plant_out": [5]}
    assert planting_months(methods, "tomato", PlantingClimate(COOL, usda_zone="4a")) == planting_months(
        methods, "tomato", PlantingClimate(COOL, usda_zone="9b")
    )
    context = PlantingClimate(TROPICAL, last_spring_frost=parse_frost_date("05-31"), first_fall_frost=parse_frost_date("06-10"))
    assert context.frost_window is None
    assert planting_months(methods, "tomato", context)["plant_out"] == (1, 2, 8, 9, 10, 11, 12)


def test_variety_and_region_comparison_follow_schedule(databases):
    db = databases[CONTINENTAL]
    variety = next(v for v in db.varieties_of("tomato") if "plant_out" in v.details)
    assert variety.details["plant_out"] == [5, 6]
    assert list(db.region_months(variety.id)) == ZONES
    assert db.region_months(variety.id)[DESERT]["plant_out"] == [2, 3, 7, 8]
    assert db.region_months("unknown") == {}
    for regional in databases.values():
        for crop in regional.all_crops:
            for action in ACTIONS:
                months = crop.months(action)
                assert tuple(sorted(set(months))) == months
                assert all(1 <= month <= 12 for month in months)


async def test_height_only_counts_near_home(hass: HomeAssistant):
    hass.config.latitude, hass.config.longitude, hass.config.elevation = 39.74, -104.99, 2700
    assert await hass.async_add_executor_job(detect_zone, hass, 39.74, -104.99) == NORDIC
    assert await hass.async_add_executor_job(detect_zone, hass, 47.61, -122.33) == TEMPERATE


async def test_saved_local_climate_reloads_garden_sensors_and_calendar(hass: HomeAssistant, entry):
    sensor_id = "sensor.moestuin_crop_database"
    default = hass.states.get(sensor_id).attributes
    assert (default["climate"], default["climate_auto"], default["climate_source"]) == (DEFAULT_REGION, True, "default")
    await hass.services.async_call(
        "todo", "add_item", {"item": "Tomaat"}, target={"entity_id": "todo.moestuin_my_garden"}, blocking=True
    )
    hass.config_entries.async_update_entry(
        entry, options={CONF_CLIMATE: CONTINENTAL, CONF_LAST_SPRING_FROST: "06-01", CONF_USDA_ZONE: "7b"}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    attrs = hass.states.get(sensor_id).attributes
    assert (attrs["climate"], attrs["climate_auto"], attrs["climate_source"]) == (CONTINENTAL, False, "manual")
    assert attrs["usda_zone"] == "7b"
    assert (attrs["last_spring_frost"], attrs["last_spring_frost_source"]) == ("06-01", "local")
    assert (attrs["first_fall_frost"], attrs["first_fall_frost_source"]) == ("10-01", "regional_reference")
    tomato = next(crop for crop in attrs["crops"] if crop["id"] == "tomato")
    assert tomato["months"]["plant_out"] == [6]
    plant = hass.states.get("sensor.moestuin_my_garden").attributes["plants"][0]
    assert plant["months"]["plant_out"] == [6]
    may, june = (month_events(entry.runtime_data, 2027, month) for month in (5, 6))
    assert not any("Tomato" in event.summary for event in may if event.uid.startswith("plant_out-"))
    assert any("Tomato" in event.summary for event in june if event.uid.startswith("plant_out-"))


async def test_florida_uses_regional_season_and_invalid_frost_values_are_safe(hass: HomeAssistant, entry):
    data = {**entry.data, CONF_LATITUDE: 25.76, CONF_LONGITUDE: -80.19}
    hass.config_entries.async_update_entry(entry, data=data, options={CONF_FIRST_FALL_FROST: "bad"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    attrs = hass.states.get("sensor.moestuin_crop_database").attributes
    assert (attrs["climate"], attrs["climate_source"]) == (TROPICAL, "location")
    assert attrs["first_fall_frost"] is None
    assert attrs["last_spring_frost"] is None
    assert 12 in feed_season(entry.runtime_data.garden.zone)


def test_seasonal_advice_uses_local_conditions(databases):
    assert water_season(WARM) == feed_season(TROPICAL) == tuple(range(1, 13))
    assert pest_months([4, 5, 9], TEMPERATE) == [4, 5, 9]
    assert {1, 2} <= outdoor_months([4], [6, 7], [3, 9, 10, 11, 12])
    assert "after your local last spring frost" in databases[CONTINENTAL].get("cucumber").tips["care"]["en"]
    assert "during your local planting months" in databases[TROPICAL].get("cucumber").tips["care"]["en"]
    for region in ZONES:
        assert all(Tips.load().for_month(month, "en", region) for month in range(1, 13))


def test_weather_unit_conversion_is_independent():
    attributes = {"temperature": 50, "temperature_unit": "°F", "precipitation_unit": "in"}
    day = {"datetime": "2027-05-15T12:00:00+00:00", "temperature": 59, "templow": 30.2, "precipitation": 0.5}
    weather = parse_forecast(attributes, "sunny", [day])
    assert weather.temperature == 10
    assert (weather.today.high, weather.today.low, weather.today.precipitation) == (15, -1, 12.7)
