"""Recurring U.S. vegetable planting windows, not USDA winter hardiness predictions.

See docs/planting-schedules/us.md for the Extension guides and NOAA station data.
A month is shown when any part of a planting window falls within it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
import re
from typing import Final

from .const import ACTION_HARVEST, ACTION_PLANT_OUT, ACTION_SOW_INDOORS, ACTION_SOW_OUTDOORS, ACTIONS

# Existing keys are retained for stored options and API consumers. These are U.S.
# growing-season profiles, not USDA hardiness zones.
TEMPERATE: Final = "temperate"  # Pacific Northwest lowlands
CONTINENTAL: Final = "continental"  # Midwest/interior Northeast
COOL: Final = "cool"  # high-elevation/intermountain short season
NORDIC: Final = "nordic"  # far north/shortest growing seasons
MILD: Final = "mild"  # inland Southeast
WARM: Final = "warm"  # central Florida/Gulf Coast mild winter
TROPICAL: Final = "tropical"  # South Florida lowlands
DESERT: Final = "desert"  # Southwest low desert
PACIFIC_SOUTH: Final = "pacific_south"  # coastal Southern California
HAWAII: Final = "hawaii"  # Hawaii low elevations
ZONES: Final = [TEMPERATE, CONTINENTAL, COOL, NORDIC, MILD, WARM, TROPICAL, DESERT, PACIFIC_SOUTH, HAWAII]
DEFAULT_REGION: Final = CONTINENTAL

# Representative NCEI 1991–2020 32 °F normals. 10%-risk thresholds: a later
# spring freeze/an earlier fall freeze is still possible. These are not local lookups.
REGIONAL_FROSTS: Final = {
    TEMPERATE: ("04-01", "10-29"),  # Portland Intl, USW00024229
    CONTINENTAL: ("05-07", "10-01"),  # Minneapolis/St Paul, USW00014922
    COOL: ("05-16", "09-25"),  # Denver Stapleton, USW00023062
    NORDIC: ("05-26", "08-29"),  # Fairbanks Intl, USW00026411
    MILD: ("04-04", "11-04"),  # Atlanta Hartsfield, USW00013874
}
TURNED_AROUND: Final = (WARM, TROPICAL, DESERT, PACIFIC_SOUTH, HAWAII)
USDA_ZONES: Final = tuple(f"{n}{part}" for n in range(1, 14) for part in ("a", "b"))
_REFERENCE_YEAR: Final = 2024  # leap year accepts recurrent Feb 29 without inferring today's date


def parse_frost_date(value: str | None) -> date | None:
    """Parse an optional recurring MM-DD date. Raise ValueError for invalid input."""
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Use MM-DD for recurring frost dates")
    return date.fromisoformat(f"{_REFERENCE_YEAR}-{value}")


@dataclass(frozen=True)
class PlantingClimate:
    """A selected U.S. region plus independent optional planting/hardiness inputs."""

    region: str = DEFAULT_REGION
    region_source: str = "default"  # default, location, or manual
    usda_zone: str | None = None
    last_spring_frost: date | None = None
    first_fall_frost: date | None = None

    @property
    def frost_window(self) -> tuple[date, date] | None:
        """Return effective planning thresholds, or None for Extension table regions."""
        if self.region not in REGIONAL_FROSTS:
            return None
        spring, fall = map(parse_frost_date, REGIONAL_FROSTS[self.region])
        assert spring is not None and fall is not None
        return self.last_spring_frost or spring, self.first_fall_frost or fall


def valid_frost_dates(spring: str | None, fall: str | None, region: str = DEFAULT_REGION) -> bool:
    """Validate formatting and require spring before fall, including regional defaults."""
    try:
        last, first = parse_frost_date(spring), parse_frost_date(fall)
    except ValueError:
        return False
    effective = PlantingClimate(region, last_spring_frost=last, first_fall_frost=first).frost_window
    return (not (last and first) or last < first) and (effective is None or effective[0] < effective[1])


@dataclass(frozen=True)
class CropTiming:
    """Weeks from last spring freeze, typical outdoor days to harvest, and optional fall sowing.

    Outdoor maturity is measured from seeding unless transplants are used and
    transplant_days is given. These are planning estimates, not harvest deadlines.
    """

    spring: tuple[int, int]
    days: int
    starts: tuple[int, int] | None = None  # weeks before transplant, longer lead first
    fall: bool = False
    harvest_days: int = 14
    transplant_days: int | None = None


# Independent U.S. timing rules by crop or shared crop habit. No input month value
# or date from the original lowlands dataset is used to place an action.
TIMINGS: Final = {
    "tomato": CropTiming((1, 4), 115, (8, 5), harvest_days=42, transplant_days=75),
    "pepper": CropTiming((2, 5), 125, (10, 8), harvest_days=35, transplant_days=75),
    "cucumber": CropTiming((1, 6), 55, (4, 2), harvest_days=28, transplant_days=48),
    "summer_squash": CropTiming((1, 7), 55, (4, 2), harvest_days=30, transplant_days=45),
    "winter_squash": CropTiming((1, 4), 100, (4, 2), transplant_days=90),
    "melon": CropTiming((2, 4), 95, (4, 2), transplant_days=80),
    "bean": CropTiming((1, 9), 55, (3, 2), harvest_days=21),
    "corn": CropTiming((1, 9), 80, (3, 2)),
    "heat": CropTiming((2, 5), 90, (6, 4), harvest_days=21, transplant_days=65),
    "basil": CropTiming((2, 8), 55, (6, 4), harvest_days=35, transplant_days=30),
    "pea": CropTiming((-5, -1), 60, harvest_days=14),
    "greens": CropTiming((-4, 0), 45, (5, 3), True, 21, 30),
    "chard": CropTiming((-2, 4), 55, (5, 3), True, 35, 40),
    "spinach": CropTiming((-5, -1), 42, fall=True, harvest_days=14),
    "radish": CropTiming((-4, 1), 28, fall=True, harvest_days=14),
    "root": CropTiming((-3, 3), 70, fall=True, harvest_days=21),
    "long_root": CropTiming((-3, 2), 115, harvest_days=21),
    "brassica": CropTiming((-3, 0), 95, (7, 5), True, 21, 65),
    "long_brassica": CropTiming((-3, 1), 125, (8, 6), harvest_days=21, transplant_days=95),
    "onion": CropTiming((-5, -1), 115, (12, 9), harvest_days=14, transplant_days=95),
    "potato": CropTiming((-3, 1), 90, harvest_days=21),
    "garlic": CropTiming((0, 0), 0),  # separate overwintering rule
    "herb": CropTiming((-2, 4), 65, (7, 5), harvest_days=35, transplant_days=45),
    "perennial": CropTiming((-3, 2), 0),  # establishment only; no perennial harvest prediction
}

CROP_GROUPS: Final = {
    group: crop_ids.split()
    for group, crop_ids in {
        "tomato": "tomato ground_cherry tomatillo currant_tomato litchi_tomato",
        "pepper": "bell_pepper chili_pepper eggplant habanero jalapeno poblano aji tabasco_pepper",
        "cucumber": "cucumber gherkin angled_luffa armenian_cucumber",
        "summer_squash": "courgette summer_squash aspergette",
        "winter_squash": "pumpkin butternut acorn_squash delicata_squash cushaw shark_fin_squash",
        "melon": "melon watermelon winter_melon",
        "bean": "green_bean runner_bean lima_bean cowpea yardlong_bean",
        "corn": "sweet_corn popcorn",
        "heat": "okra sweet_potato summer_purslane nz_spinach lemongrass shiso stevia",
        "basil": "basil purple_basil",
        "pea": "pea snow_pea marrowfat_pea broad_bean",
        "greens": "lettuce romaine iceberg_lettuce endive escarole frisee lambs_lettuce rocket mustard mustard_greens "
        "pak_choi chinese_cabbage mibuna mizuna radicchio cress",
        "chard": "swiss_chard kale cavolo_nero collard_greens",
        "spinach": "spinach winter_purslane",
        "radish": "radish rat_tail_radish",
        "root": "carrot beetroot turnip turnip_greens daikon kohlrabi rutabaga",
        "long_root": "parsnip salsify scorzonera hamburg_parsley chicory",
        "brassica": "broccoli cauliflower cabbage pointed_cabbage romanesco red_cabbage savoy_cabbage",
        "long_brassica": "brussels_sprouts celeriac celery leaf_celery fennel leek",
        "onion": "onion red_onion onion_seed spring_onion shallot",
        "potato": "potato",
        "garlic": "garlic elephant_garlic",
        "herb": "parsley dill coriander chives garlic_chives oregano sage rosemary thyme mint chervil "
        "tarragon lemon_balm savory marjoram sorrel chamomile hyssop",
        "perennial": "strawberry rhubarb asparagus horseradish lovage artichoke",
    }.items()
}
_GROUP_OF: Final = {crop: group for group, crops in CROP_GROUPS.items() for crop in crops}

# Whole months covered by crop-family/crop-specific Extension windows. A blank
# group means that the climate has no supported data for it, not that it cannot grow.
REGIONAL_MONTHS: Final = {
    WARM: {  # UF/IFAS Central Florida
        "tomato": (1, 2, 8, 9), "pepper": (1, 2, 3, 8, 9), "eggplant": (1, 2, 8, 9),
        "cucumber": (1, 2, 3, 9), "summer_squash": (1, 2, 3, 8, 9), "winter_squash": (1, 2, 3, 4, 8, 9),
        "melon": (1, 2, 3), "bean": (2, 3, 4, 8, 9), "corn": (1, 2, 3, 4),
        "greens": (1, 2, 9, 10, 11, 12), "chard": (1, 2, 9, 10, 11, 12),
        "spinach": (1, 2, 3, 9, 10, 11, 12), "radish": (1, 2, 3, 9, 10, 11, 12),
        "root": (1, 2, 9, 10, 11, 12), "brassica": (1, 2, 9, 10, 11, 12),
        "pea": (1, 2, 11, 12), "potato": (1, 2, 11, 12), "pumpkin": (7,),
        "sweet_potato": (2, 3, 4, 5, 6), "okra": (2, 3, 4, 5, 6, 7, 8),
    },
    TROPICAL: {  # UF/IFAS South Florida
        "tomato": (1, 2, 8, 9, 10, 11, 12), "pepper": (1, 2, 8, 9, 10, 11, 12),
        "cucumber": (1, 2, 9, 10, 11, 12), "summer_squash": (1, 2, 3, 8, 9, 10, 11, 12),
        "winter_squash": (1, 2, 3, 8, 9, 10, 11, 12), "melon": (1, 2, 12),
        "bean": (1, 2, 3, 4, 9, 10, 11, 12), "corn": (1, 2, 3, 10, 11, 12),
        "greens": (1, 2, 9, 10, 11, 12), "chard": (1, 2, 9, 10, 11, 12),
        "spinach": (1, 2, 10, 11, 12), "radish": (1, 2, 3, 10, 11, 12),
        "root": (1, 10, 11, 12), "brassica": (1, 10, 11, 12), "cabbage": (1, 9, 10, 11, 12),
        "pea": (1, 2, 11, 12), "potato": (1, 10, 11, 12), "pumpkin": (8,),
        "sweet_potato": (1, 2, 3, 4, 5, 6, 7, 8, 9, 12), "okra": (1, 2, 3, 4, 5, 6, 7, 8, 9, 10),
    },
    DESERT: {  # University of Arizona, Maricopa County
        "tomato": (2, 3, 7, 8), "pepper": (2, 3, 7, 8), "cucumber": (3, 4, 8, 9),
        "summer_squash": (3, 4, 8, 9), "winter_squash": (3, 4, 7, 8), "melon": (3, 4, 5),
        "bean": (3, 4, 8, 9), "corn": (2, 3, 4, 7, 8), "greens": (1, 2, 9, 10, 11, 12),
        "spinach": (1, 2, 10, 11, 12), "chard": (1, 2, 9, 10, 11, 12),
        "root": (1, 2, 9, 10, 11, 12), "radish": (1, 2, 3, 9, 10, 11, 12),
        "brassica": (1, 2, 9, 10, 11, 12), "pea": (1, 2, 10, 11, 12),
        "garlic": (10,), "potato": (1, 2), "okra": (4, 5, 6, 7),
    },
    PACIFIC_SOUTH: {  # UC Cooperative Extension, coastal San Diego
        "tomato": (3, 4, 5, 6, 7), "pepper": (4, 5, 6, 7), "eggplant": (4, 5, 6),
        "cucumber": (3, 4, 5, 6, 7), "summer_squash": (3, 4, 5, 6, 7, 8),
        "winter_squash": (4, 5, 6), "melon": (4, 5, 6), "bean": (3, 4, 5, 6, 7, 8),
        "lima_bean": (4, 5, 6, 7), "corn": (3, 4, 5, 6, 7), "okra": (4, 5, 6),
        "sweet_potato": (4, 5, 6), "greens": (1, 2, 3, 4, 9, 10, 11, 12),
        "chard": (1, 2, 3, 4, 5, 6, 9, 10, 11, 12), "spinach": (1, 2, 3, 4, 9, 10, 11, 12),
        "root": (1, 2, 3, 4, 9, 10, 11, 12), "radish": (1, 2, 3, 4, 5, 9, 10, 11, 12),
        "brassica": (1, 2, 9, 10, 11, 12), "potato": (2, 3, 8, 9),
        "pea": (1, 2, 3, 9, 10, 11, 12), "onion": (10, 11, 12), "spring_onion": (1, 2, 3, 4, 5, 9, 10, 11, 12),
    },
    HAWAII: {  # UH CTAHR low elevation
        "tomato": (1, 2, 3, 4, 5, 9, 10, 11, 12), "eggplant": tuple(range(1, 13)),
        "green_bean": tuple(range(1, 13)), "lima_bean": tuple(range(1, 13)),
        "carrot": tuple(range(1, 13)), "beetroot": tuple(range(1, 13)),
        "swiss_chard": tuple(range(1, 13)), "spring_onion": tuple(range(1, 13)),
        "brassica": (1, 2, 11, 12), "lettuce": (1, 2, 3, 4, 9, 10, 11, 12),
        "romaine": (1, 2, 3, 4, 9, 10, 11, 12), "iceberg_lettuce": (1, 2, 11, 12),
    },
}


def _days(first: date, last: date) -> set[date]:
    return {first + timedelta(days=step) for step in range((last - first).days + 1)}


def _month_days(months: Iterable[int]) -> set[date]:
    result: set[date] = set()
    for month in months:
        first = date(_REFERENCE_YEAR, month, 1)
        next_month = date(_REFERENCE_YEAR + (month == 12), month % 12 + 1, 1)
        result.update(_days(first, next_month - timedelta(days=1)))
    return result


def planting_months(
    months: Mapping[str, Iterable[int]], crop_id: str | None, climate: PlantingClimate
) -> dict[str, tuple[int, ...]]:
    """Generate supported monthly actions. The incoming months indicate methods only."""
    actions = tuple((action, bool(tuple(months[action] or ()))) for action in ACTIONS if action in months)
    return dict(_planting_months(actions, crop_id or "", climate.region, climate.frost_window))


@lru_cache(maxsize=4096)
def _planting_months(
    actions: tuple[tuple[str, bool], ...], crop_id: str, region: str, frost: tuple[date, date] | None
) -> tuple[tuple[str, tuple[int, ...]], ...]:
    if not (group := _GROUP_OF.get(crop_id)):
        # The only location-independent exception is year-round indoor growing.
        return tuple((action, tuple(range(1, 13)) if crop_id == "alfalfa" and listed else ()) for action, listed in actions)
    rule = TIMINGS[group]
    requested = {action for action, listed in actions if listed}
    direct_days = rule.days
    transplant_days = rule.transplant_days or direct_days
    if frost:
        spring, fall = frost
        # Fall planting must leave time to mature. Cool-season crops can take a
        # light freeze; this forecast-free calendar uses the freeze as its cutoff.
        starting = _days(*(spring + timedelta(weeks=w) for w in rule.spring))
        last_limit = min(fall, date(_REFERENCE_YEAR, 7, 15)) if group in {"greens", "spinach", "pea", "radish"} else fall
        bounds = {ACTION_PLANT_OUT: transplant_days, ACTION_SOW_OUTDOORS: direct_days}
        outdoor = {}
        for action, maturity in bounds.items():
            allowed = {day for day in starting if not maturity or day + timedelta(days=maturity) <= last_limit}
            if rule.fall:
                latest_fall = fall - timedelta(days=maturity + 7)
                first_fall = max(date(_REFERENCE_YEAR, 7, 15), latest_fall - timedelta(weeks=3))
                allowed.update(_days(first_fall, latest_fall))
            outdoor[action] = allowed
        if group == "garlic":
            outdoor = {ACTION_PLANT_OUT: _days(fall - timedelta(weeks=1), fall + timedelta(weeks=2))}
    else:
        table = REGIONAL_MONTHS.get(region, {})
        days = _month_days(table.get(crop_id, table.get(group, ())))
        outdoor = {ACTION_PLANT_OUT: days, ACTION_SOW_OUTDOORS: days}

    dates_by_action = {action: days for action, days in outdoor.items() if action in requested}
    grow_from = dates_by_action.get(ACTION_PLANT_OUT, set()) | dates_by_action.get(ACTION_SOW_OUTDOORS, set())
    if ACTION_SOW_INDOORS in requested and rule.starts and grow_from:
        advance, minimum = rule.starts
        dates_by_action[ACTION_SOW_INDOORS] = {
            start - timedelta(weeks=w) for start in grow_from for w in range(minimum, advance + 1)
        }
    if ACTION_HARVEST in requested:
        harvest: set[date] = set()
        if group == "garlic" and grow_from:
            harvest.update(_month_days((5, 6) if region == DESERT else (6, 7)))
        elif crop_id == "strawberry" and frost and grow_from:
            # A June-bearing, established plant, not a harvest from this year's transplants.
            harvest.update(_days(frost[0] + timedelta(weeks=4), min(frost[0] + timedelta(weeks=9), frost[1])))
        elif rule.days:
            for action, maturity in ((ACTION_PLANT_OUT, transplant_days), (ACTION_SOW_OUTDOORS, direct_days)):
                for start in dates_by_action.get(action, ()):
                    ripe = start + timedelta(days=maturity)
                    harvest.update(_days(ripe, min(ripe + timedelta(days=rule.harvest_days), frost[1]) if frost else ripe + timedelta(days=rule.harvest_days)))
        dates_by_action[ACTION_HARVEST] = harvest
    return tuple((action, tuple(sorted({day.month for day in dates_by_action.get(action, ())}))) for action, _ in actions)
