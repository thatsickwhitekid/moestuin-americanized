"""U.S. planting regions, local frost options, and seasonal advice."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from functools import cache
import gzip
import json
from math import asin, cos, isfinite, radians, sin, sqrt
from pathlib import Path
import re
from typing import TYPE_CHECKING, Final

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE

from .const import ACTIONS, FERTILIZE_MONTHS, FROST_SEASON_MONTHS, SOW_SEASON_MONTHS, WATER_SEASON_MONTHS
from .us_schedule import (
    CONTINENTAL as CONTINENTAL,
    COOL as COOL,
    DEFAULT_REGION as DEFAULT_REGION,
    DESERT as DESERT,
    HAWAII as HAWAII,
    MILD as MILD,
    NORDIC as NORDIC,
    PACIFIC_SOUTH as PACIFIC_SOUTH,
    REGIONAL_FROSTS as REGIONAL_FROSTS,
    TEMPERATE as TEMPERATE,
    TROPICAL as TROPICAL,
    TURNED_AROUND as TURNED_AROUND,
    USDA_ZONES as USDA_ZONES,
    WARM as WARM,
    ZONES as ZONES,
    PlantingClimate as PlantingClimate,
    parse_frost_date as parse_frost_date,
    planting_months,
    valid_frost_dates as valid_frost_dates,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .crops import Crop, Variety

CONF_CLIMATE: Final = "climate"
CONF_USDA_ZONE: Final = "usda_zone"
CONF_LAST_SPRING_FROST: Final = "last_spring_frost"
CONF_FIRST_FALL_FROST: Final = "first_fall_frost"
AUTO: Final = "auto"

# Approximate growing-season profiles for representative U.S. cities and elevations.
AMERICAN_PLACES: Final[tuple[tuple[str, float, float, str, int], ...]] = (
    ("San Luis Obispo", 35.3, -120.7, PACIFIC_SOUTH, 70),
    ("Imperial", 32.8, -115.6, DESERT, -20), ("Palm Springs", 33.8, -116.5, DESERT, 150),
    # Pacific coast
    ("Seattle", 47.6, -122.3, TEMPERATE, 50), ("Portland OR", 45.5, -122.7, TEMPERATE, 20),
    ("Eugene", 44.0, -123.1, TEMPERATE, 130), ("Medford", 42.3, -122.9, TEMPERATE, 420),
    ("Eureka", 40.8, -124.2, TEMPERATE, 10), ("Redding", 40.6, -122.4, MILD, 170),
    ("Sacramento", 38.6, -121.5, MILD, 10), ("San Francisco", 37.8, -122.4, MILD, 20),
    ("San Jose", 37.3, -121.9, MILD, 25), ("Fresno", 36.7, -119.8, MILD, 90),
    ("Bakersfield", 35.4, -119.0, MILD, 120), ("Santa Barbara", 34.4, -119.7, PACIFIC_SOUTH, 20),
    ("Los Angeles", 34.1, -118.2, PACIFIC_SOUTH, 90), ("Riverside", 34.0, -117.4, PACIFIC_SOUTH, 250),
    ("San Diego", 32.7, -117.2, PACIFIC_SOUTH, 20),
    # Mountains and deserts
    ("Spokane", 47.7, -117.4, CONTINENTAL, 570),
    ("Yakima", 46.6, -120.5, CONTINENTAL, 330), ("Bend", 44.1, -121.3, NORDIC, 1100),
    ("Boise", 43.6, -116.2, CONTINENTAL, 820), ("Missoula", 46.9, -114.0, COOL, 980),
    ("Bozeman", 45.7, -111.0, NORDIC, 1460), ("Billings", 45.8, -108.5, CONTINENTAL, 950),
    ("Reno", 39.5, -119.8, CONTINENTAL, 1370), ("Salt Lake City", 40.8, -111.9, CONTINENTAL, 1290),
    ("Idaho Falls", 43.5, -112.0, COOL, 1430), ("Casper", 42.8, -106.3, COOL, 1560),
    ("Cheyenne", 41.1, -104.8, COOL, 1850), ("Denver", 39.7, -105.0, COOL, 1610),
    ("Grand Junction", 39.1, -108.6, CONTINENTAL, 1400), ("Albuquerque", 35.1, -106.6, CONTINENTAL, 1620),
    ("Flagstaff", 35.2, -111.7, NORDIC, 2110), ("Las Vegas", 36.2, -115.1, DESERT, 610),
    ("Phoenix", 33.4, -112.1, DESERT, 330), ("Yuma", 32.7, -114.6, DESERT, 40), ("Tucson", 32.2, -110.9, DESERT, 730),
    ("El Paso", 31.8, -106.5, MILD, 1140),
    # Plains and Midwest
    ("Rapid City", 44.1, -103.2, CONTINENTAL, 980), ("Bismarck", 46.8, -100.8, NORDIC, 510),
    ("Fargo", 46.9, -96.8, COOL, 275), ("Sioux Falls", 43.5, -96.7, CONTINENTAL, 450),
    ("Minneapolis", 45.0, -93.3, CONTINENTAL, 255), ("Duluth", 46.8, -92.1, NORDIC, 215),
    ("Madison", 43.1, -89.4, CONTINENTAL, 265), ("Marquette", 46.5, -87.4, COOL, 200),
    ("Omaha", 41.3, -96.0, CONTINENTAL, 330), ("Des Moines", 41.6, -93.6, CONTINENTAL, 290),
    ("Kansas City", 39.1, -94.6, CONTINENTAL, 275), ("Wichita", 37.7, -97.3, CONTINENTAL, 400),
    ("Dodge City", 37.8, -100.0, CONTINENTAL, 760), ("St. Louis", 38.6, -90.2, CONTINENTAL, 140),
    ("Chicago", 41.9, -87.6, CONTINENTAL, 180), ("Detroit", 42.3, -83.0, CONTINENTAL, 180),
    ("Traverse City", 44.8, -85.6, CONTINENTAL, 180), ("Indianapolis", 39.8, -86.2, CONTINENTAL, 220),
    ("Columbus", 40.0, -83.0, CONTINENTAL, 240), ("Cleveland", 41.5, -81.7, CONTINENTAL, 200),
    ("Cincinnati", 39.1, -84.5, CONTINENTAL, 150), ("Louisville", 38.3, -85.8, CONTINENTAL, 140),
    # South
    ("Amarillo", 35.2, -101.8, CONTINENTAL, 1100), ("Lubbock", 33.6, -101.9, MILD, 980),
    ("Oklahoma City", 35.5, -97.5, MILD, 370), ("Dallas", 32.8, -96.8, MILD, 130),
    ("Austin", 30.3, -97.7, MILD, 150), ("San Antonio", 29.4, -98.5, WARM, 200),
    ("Houston", 29.8, -95.4, WARM, 15), ("Corpus Christi", 27.8, -97.4, WARM, 5),
    ("Brownsville", 25.9, -97.5, WARM, 10), ("Little Rock", 34.7, -92.3, MILD, 100),
    ("Memphis", 35.1, -90.0, MILD, 100), ("Nashville", 36.2, -86.8, MILD, 170),
    ("Knoxville", 36.0, -83.9, MILD, 270), ("Shreveport", 32.5, -93.8, MILD, 50),
    ("Jackson", 32.3, -90.2, MILD, 90), ("Birmingham AL", 33.5, -86.8, MILD, 190),
    ("Atlanta", 33.7, -84.4, MILD, 320), ("Asheville", 35.6, -82.6, CONTINENTAL, 650),
    ("Charlotte", 35.2, -80.8, MILD, 230), ("Raleigh", 35.8, -78.6, MILD, 95),
    ("Norfolk", 36.9, -76.3, MILD, 5), ("Columbia", 34.0, -81.0, MILD, 90), ("Charleston", 32.8, -79.9, WARM, 5),
    ("Savannah", 32.1, -81.1, WARM, 15), ("New Orleans", 30.0, -90.1, WARM, 0), ("Mobile", 30.7, -88.0, WARM, 5),
    ("Tallahassee", 30.4, -84.3, WARM, 60), ("Jacksonville", 30.3, -81.7, WARM, 5),
    ("Orlando", 28.5, -81.4, WARM, 30), ("Tampa", 27.9, -82.5, WARM, 10),
    ("Fort Myers", 26.6, -81.9, TROPICAL, 5), ("West Palm Beach", 26.7, -80.1, TROPICAL, 5),
    ("Miami", 25.8, -80.2, TROPICAL, 5), ("Key West", 24.6, -81.8, TROPICAL, 0),
    # East
    ("Richmond", 37.5, -77.4, CONTINENTAL, 50), ("Roanoke", 37.3, -79.9, CONTINENTAL, 290),
    ("Washington", 38.9, -77.0, CONTINENTAL, 20), ("Baltimore", 39.3, -76.6, CONTINENTAL, 10),
    ("Charleston WV", 38.3, -81.6, CONTINENTAL, 180), ("Pittsburgh", 40.4, -80.0, CONTINENTAL, 300),
    ("Philadelphia", 40.0, -75.2, CONTINENTAL, 10), ("New York", 40.7, -74.0, CONTINENTAL, 10),
    ("Albany", 42.7, -73.8, CONTINENTAL, 50), ("Syracuse", 43.0, -76.1, CONTINENTAL, 120),
    ("Buffalo", 42.9, -78.9, CONTINENTAL, 180), ("Hartford", 41.8, -72.7, CONTINENTAL, 20),
    ("Boston", 42.4, -71.1, CONTINENTAL, 10), ("Burlington", 44.5, -73.2, CONTINENTAL, 60),
    ("Concord", 43.2, -71.5, COOL, 90), ("Portland ME", 43.7, -70.3, CONTINENTAL, 20),
    ("Bangor ME", 44.8, -68.8, COOL, 40), ("Caribou", 46.9, -68.0, NORDIC, 190),
    ("Nome", 64.5, -165.4, NORDIC, 10), ("Bethel", 60.8, -161.8, NORDIC, 35),
    ("Utqiagvik", 71.3, -156.8, NORDIC, 5), ("Unalaska", 53.9, -166.5, NORDIC, 5),
    ("Adak", 51.9, -176.6, NORDIC, 5), ("Bettles", 66.9, -151.5, NORDIC, 195),
    # Alaska, Hawaii and Puerto Rico
    ("Juneau", 58.3, -134.4, COOL, 10),
    ("Anchorage", 61.2, -149.9, COOL, 30), ("Fairbanks", 64.8, -147.7, NORDIC, 135),
    ("Honolulu", 21.3, -157.9, HAWAII, 5), ("Hilo", 19.7, -155.1, HAWAII, 10),
    ("San Juan", 18.5, -66.1, TROPICAL, 5), ("Kahului", 20.9, -156.5, HAWAII, 15),
    ("Lihue", 22.0, -159.3, HAWAII, 45),
)

MAX_DISTANCE_AMERICA_KM: Final = 500
CLIMB_M: Final = 600
HIGHER: Final = {
    HAWAII: HAWAII, TROPICAL: MILD, DESERT: MILD, PACIFIC_SOUTH: MILD, WARM: MILD,
    MILD: CONTINENTAL, TEMPERATE: COOL, CONTINENTAL: COOL, COOL: NORDIC, NORDIC: NORDIC,
}
NEAR_HOME_KM: Final = 10


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    half = sin(radians(lat2 - lat1) / 2) ** 2
    half += cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lon2 - lon1) / 2) ** 2
    return 12742 * asin(sqrt(min(1, half)))


@cache
def _us_boundary() -> tuple:
    """Load Census polygons and precompute ring bounds; blocking on first call."""
    with gzip.open(Path(__file__).parent / "data" / "us_boundary.json.gz", "rt", encoding="utf-8") as file:
        return tuple(
            tuple((min(xs), max(xs), min(ys), max(ys), ring) for ring in rings for xs, ys in [list(zip(*ring))])
            for rings in json.load(file)
        )


def _within_us(latitude: float, longitude: float) -> bool:
    x, y = longitude * 1000, latitude * 1000
    for rings in _us_boundary():
        inside = False
        for left, right, bottom, top, points in rings:
            if not (left <= x <= right and bottom <= y <= top):
                continue
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                if (y1 > y) != (y2 > y) and x < x1 + (x2 - x1) * (y - y1) / (y2 - y1):
                    inside = not inside
        if inside:
            return True
    return False


def zone_for(latitude: float | None, longitude: float | None, elevation: float | None = None) -> str | None:
    """Estimate a U.S. growing region, or return None without suitable coverage."""
    if (
        latitude is None or longitude is None
        or not isfinite(latitude) or not isfinite(longitude)
        or not (17 < latitude < 73 and (-180 <= longitude < -64 or 170 < longitude <= 180))
        or not _within_us(latitude, longitude)
    ):
        return None
    distance, zone, height = min(
        (_distance_km(latitude, longitude, lat, lon), zone, height)
        for _name, lat, lon, zone, height in AMERICAN_PLACES
    )
    if distance > MAX_DISTANCE_AMERICA_KM:
        return None
    return HIGHER[zone] if elevation is not None and elevation >= height + CLIMB_M else zone


def detect_zone(hass: HomeAssistant, latitude: float | None, longitude: float | None) -> str | None:
    """Use the garden location; use home elevation only near home."""
    home = hass.config
    if latitude is None or longitude is None:
        latitude, longitude = home.latitude, home.longitude
    near = _distance_km(latitude, longitude, home.latitude, home.longitude) <= NEAR_HOME_KM
    return zone_for(latitude, longitude, home.elevation if near else None)


def planting_region(hass: HomeAssistant, chosen: object, latitude: float | None, longitude: float | None) -> tuple[str, str]:
    """Resolve a U.S. region and indicate how it was selected."""
    if isinstance(chosen, str) and chosen in ZONES:
        return chosen, "manual"
    auto = detect_zone(hass, latitude, longitude)
    return (auto, "location") if auto else (DEFAULT_REGION, "default")


def garden_climate(hass: HomeAssistant, entry: ConfigEntry) -> PlantingClimate:
    """Resolve the garden's saved U.S. planting region and optional local inputs."""
    def option(key: str) -> object:
        return entry.options.get(key, entry.data.get(key))

    region, source = planting_region(hass, option(CONF_CLIMATE), option(CONF_LATITUDE), option(CONF_LONGITUDE))
    usda = option(CONF_USDA_ZONE)
    spring, fall = option(CONF_LAST_SPRING_FROST), option(CONF_FIRST_FALL_FROST)
    if not valid_frost_dates(spring, fall, region):
        spring = fall = None  # stale/invalid values should not make HA fail to start
    return PlantingClimate(
        region, source, usda if isinstance(usda, str) and usda in USDA_ZONES else None,
        parse_frost_date(spring), parse_frost_date(fall),
    )


def garden_zone(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """Return the region ID for callers that do not require the full climate."""
    return garden_climate(hass, entry).region


DESCRIPTIONS: Final = {
    TEMPERATE: "the U.S. Pacific Northwest lowlands",
    CONTINENTAL: "the U.S. Midwest or interior Northeast",
    COOL: "a short-season, high-elevation or intermountain U.S. region",
    NORDIC: "an unusually short-season U.S. region such as interior Alaska",
    MILD: "the inland Southeastern United States",
    WARM: "a mild-winter U.S. Gulf Coast region such as Central Florida",
    TROPICAL: "the South Florida lowlands",
    DESERT: "the hot low deserts of the Southwestern United States",
    PACIFIC_SOUTH: "coastal Southern California",
    HAWAII: "the low elevations of Hawaii",
}


# ---------- the season in general ----------

SOW_SEASON: Final[dict[str, tuple[int, ...]]] = {
    COOL: (4, 5, 6, 7, 8),
    NORDIC: (5, 6, 7, 8),
    MILD: (2, *SOW_SEASON_MONTHS, 10),
    WARM: (1, 2, 3, 4, 5, 8, 9, 10, 11, 12),
    TROPICAL: (1, 2, 3, 8, 9, 10, 11, 12),
}
FROST_SEASON: Final[dict[str, tuple[int, ...]]] = {
    NORDIC: (5, 6, 7, 8, 9),
    MILD: (3, *FROST_SEASON_MONTHS),
    WARM: (1, 2, 3, 11, 12),
    TROPICAL: (1, 2, 12),
}
ALL_YEAR: Final = tuple(range(1, 13))
WATER_SEASON: Final[dict[str, tuple[int, ...]]] = {
    NORDIC: (5, 6, 7, 8, 9),
    MILD: (3, *WATER_SEASON_MONTHS, 11),
    WARM: ALL_YEAR,
    TROPICAL: ALL_YEAR,
}
FEED_SEASON: Final[dict[str, tuple[int, ...]]] = {
    NORDIC: (5, 6, 7, 8),
    MILD: (3, *FERTILIZE_MONTHS, 10),
    WARM: ALL_YEAR,
    TROPICAL: ALL_YEAR,
}


def sow_season(zone: str) -> tuple[int, ...]:
    """Return the months in which advice on sowing outside makes sense."""
    return SOW_SEASON.get(zone, ALL_YEAR if zone in TURNED_AROUND else SOW_SEASON_MONTHS)


def frost_season(zone: str) -> tuple[int, ...]:
    """Return the months in which a general frost warning is useful."""
    return FROST_SEASON.get(zone, ALL_YEAR if zone in TURNED_AROUND else FROST_SEASON_MONTHS)


def water_season(zone: str) -> tuple[int, ...]:
    """Return the months in which open ground may need water."""
    return WATER_SEASON.get(zone, ALL_YEAR if zone in TURNED_AROUND else WATER_SEASON_MONTHS)


def feed_season(zone: str) -> tuple[int, ...]:
    """Return the months in which plants are fed."""
    return FEED_SEASON.get(zone, ALL_YEAR if zone in TURNED_AROUND else FERTILIZE_MONTHS)


def pest_months(months: Iterable[int], zone: str) -> list[int]:
    """Return the months in which a pest or disease is about."""
    own = set(months)
    if zone in (TROPICAL, HAWAII):
        return list(ALL_YEAR)
    if zone == WARM:  # spring starts two months earlier and autumn lasts two months longer
        return sorted({(m + shift - 1) % 12 + 1 for m in own for shift in (-2, 0, 2)} | own)
    if zone == NORDIC:
        return sorted({m for m in own if 5 <= m <= 9} or own)
    return sorted(own)


# Replace fixed lowland frost advice in crop text with local guidance.
_FROST_TEXT: Final = {
    "nl": (r"\b(?:pas )?na half mei\b", "na de laatste plaatselijke voorjaarsvorst", "in de plaatselijke plantmaanden"),
    "en": (r"\b(?:only )?after mid-May\b", "after your local last spring frost", "during your local planting months"),
    "fr": (r"\baprès la mi-mai\b", "après les dernières gelées printanières locales", "pendant les mois de plantation locaux"),
    "de": (r"\b(?:erst )?nach Mitte Mai\b", "nach dem örtlichen letzten Frühlingsfrost", "während der örtlichen Pflanzmonate"),
}
_TIP_MONTHS: Final = {
    "nl": r"januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december",
    "en": r"January|February|March|April|May|June|July|August|September|October|November|December",
    "fr": r"janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre",
    "de": r"Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember",
}
_LOCAL_TIP: Final = {
    "nl": "Raadpleeg de plaatselijke plantkalender.",
    "en": "Check the local planting calendar.",
    "fr": "Consultez le calendrier de plantation local.",
    "de": "Beachte den örtlichen Pflanzkalender.",
}


def _local_tip(key: str, language: str, value: str, zone: str) -> str:
    if language not in _FROST_TEXT:
        return value
    expression, frost, table = _FROST_TEXT[language]
    value = re.sub(expression, table if zone in TURNED_AROUND else frost, value)
    if key not in {"care", "fertilizer", "thinning", "water"}:
        return value
    # Preserve cultivation advice, but don't publish month claims for the source garden.
    sentences = re.split(r"(?<=[.!?])\s+", value)
    return " ".join(s for s in sentences if not re.search(rf"\b(?:{_TIP_MONTHS[language]})\b", s)) or _LOCAL_TIP[language]


def adapt_tips(tips: dict[str, dict[str, str]], zone: str, crop_id: str | None = None) -> dict[str, dict[str, str]]:
    """Remove the source garden's fixed month assumptions from cultivation advice."""
    return {
        key: {language: _local_tip(key, language, value, zone) for language, value in texts.items()}
        for key, texts in tips.items()
    }


def zone_months(
    months: Mapping[str, Iterable[int]], min_temp_c: float | None, zone: str, crop_id: str | None = None
) -> dict[str, tuple[int, ...]]:
    """Return U.S. reference months, independently of the crop's damage temperature."""
    return planting_months(months, crop_id, PlantingClimate(zone))


def adapt_crop(crop: Crop, climate: PlantingClimate) -> Crop:
    """Return a crop with the supported regional calendar."""
    return replace(crop, **planting_months({a: crop.months(a) for a in ACTIONS}, crop.id, climate))


def adapt_variety(variety: Variety, crop: Crop, climate: PlantingClimate) -> Variety:
    """Keep variety-specific action availability without inheriting old dates."""
    # If the variety supplies only some actions, inherit the crop's other actions
    # while calculating linked indoor/harvest windows; don't synthesize overrides.
    own = {action: variety.details[action] for action in ACTIONS if action in variety.details}
    if not own:
        return variety
    methods = {action: own.get(action, crop.months(action)) for action in ACTIONS}
    moved = planting_months(methods, crop.id, climate)
    return replace(variety, details={**variety.details, **{action: list(moved[action]) for action in own}})
