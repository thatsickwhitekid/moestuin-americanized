"""US crop labels do not replace the IDs and aliases used to look up plants."""

import pytest

from custom_components.moestuin.crops import CropDatabase
from custom_components.moestuin.guide import guide_list
from custom_components.moestuin.microgreens import MicrogreenDatabase


@pytest.fixture(scope="module")
def crops() -> CropDatabase:
    """Load the catalog once for tests of canonical and alternate names."""
    return CropDatabase.load(language="en")


@pytest.mark.parametrize(
    ("crop_id", "label", "legacy"),
    [
        ("courgette", "Zucchini", "Courgette"),
        ("eggplant", "Eggplant", "Aubergine"),
        ("beetroot", "Beet", "Beetroot"),
        ("rocket", "Arugula", "Rocket"),
        ("lambs_lettuce", "Mâche", "Lamb’s lettuce"),
        ("green_bean", "Green bean", "French bean"),
        ("broad_bean", "Fava bean", "Broad bean"),
        ("snow_pea", "Snow pea", "Mangetout"),
        ("spring_onion", "Scallion", "Spring onion"),
        ("pak_choi", "Bok choy", "Pak choi"),
        ("swede", "Rutabaga", "Swede"),
        ("cime_di_rapa", "Broccoli rabe", "Cime di rapa"),
        ("wild_rocket", "Wild arugula", "Wild rocket"),
    ],
)
def test_us_crop_names(crops: CropDatabase, crop_id: str, label: str, legacy: str) -> None:
    """The US name, old label and stable ID still select the same plant."""
    crop = crops.get(crop_id)
    assert crop is not None
    assert crop.name("en") == label
    assert crops.find(crop_id) is crops.find(f"  {label.upper()}  ") is crops.find(legacy) is crop


def test_variety_and_guide_search(crops: CropDatabase) -> None:
    """Renaming the crop prefix does not hide named cultivars from either search."""
    variety = crops.variety("beetroot_bulls_blood")
    assert variety is not None
    assert variety.name("en") == "Beet 'Bull's Blood'"
    assert crops.find_variety(variety.name("en")) is variety
    assert crops.find_variety("Beetroot 'Bull's Blood'") is variety
    assert crops.find_variety("beetroot bulls blood") is variety
    assert crops.find_variety("Rocket") is None  # a crop alias, not the potato cultivar

    guide = {item["id"]: item for item in guide_list(crops, "en")}
    assert guide["rocket"]["name"] == "Arugula"
    assert guide["rocket"]["icon"] == "rocket"
    assert "rocket" in guide["rocket"]["search"]
    assert "beetroot bull's blood" in guide[variety.id]["search"]


@pytest.mark.parametrize(
    ("crop_id", "label", "legacy"),
    [
        ("rocket", "Arugula", "Rocket"),
        ("beetroot", "Beet", "Beetroot"),
        ("coriander", "Cilantro", "Coriander"),
        ("linseed", "Flaxseed", "Linseed"),
    ],
)
def test_us_microgreen_names(crop_id: str, label: str, legacy: str) -> None:
    """Trays keep their existing crop IDs and both forms still start new trays."""
    crops = MicrogreenDatabase.load(language="en")
    crop = crops.get(crop_id)
    assert crop is not None
    assert crops.find(label) is crops.find(legacy) is crop
    assert crop.describe("en")["name"] == label
    assert legacy.casefold() in crop.describe("en")["search"]
