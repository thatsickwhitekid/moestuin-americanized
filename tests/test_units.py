"""US display units preserve the existing metric storage and service contract."""

from datetime import timedelta
from pathlib import Path
import shutil
import subprocess

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.moestuin.garden import GardenPlant
from custom_components.moestuin.notifications import build_messages
from custom_components.moestuin.voice import GardenVoice

from .conftest import make_forecast


@pytest.mark.parametrize(
    "forecast", [{"forecast": make_forecast([-2, 5, 5, 5, 5, 5], [20] * 6, [25.4, 0, 0, 0, 0, 0])}],
)
async def test_us_weather_messages(hass: HomeAssistant, entry) -> None:
    """Forecast decisions and entity attributes stay metric; notifications do not."""
    hass.config.units = US_CUSTOMARY_SYSTEM
    data = entry.runtime_data
    assert data.weather.data.today.low == -2
    assert data.weather.data.today.precipitation == 25.4
    assert hass.states.get("binary_sensor.moestuin_night_frost").attributes["lowest_temperature"] == -2
    (weekend,) = build_messages(data, dt_util.now())
    assert "28/68°F 1 in of rain" in weekend
    (urgent,) = build_messages(data, dt_util.now() - timedelta(days=1))
    assert "28.4°F" in urgent
    assert "°C" not in weekend + urgent


async def test_us_plant_description_and_harvest(hass: HomeAssistant, entry) -> None:
    """Describe a plant in US units and keep custom voice weights metric on disk."""
    hass.config.units = US_CUSTOMARY_SYSTEM
    data = entry.runtime_data
    plant = GardenPlant(uid="p", name="Test", source="manual", details={
        "min_temp_c": 0, "germination_min_c": 20, "water_l_m2_week": 25.4,
        "spacing_cm": 30.48, "row_spacing_cm": 60.96,
    })
    metric = plant.describe("en")
    us = plant.describe("en", units=data.display_units)
    assert "0°C" in metric and "30.48 cm" in metric
    assert "32°F" in us and "68°F" in us
    assert "12 in" in us and "24 in" in us and "1 in per week" in us
    assert plant.details["spacing_cm"] == 30.48
    assert data.display_units.tip("Earth up at 15 to 20 cm. Sow at 20 to 28°C.") == (
        "Earth up at 5.9 to 7.9 in. Sow at 68 to 82 °F."
    )

    voice = GardenVoice(hass, data)
    response = await voice.async_handle_intent(
        {"plant": "tomato", "action": "harvest", "amount": 2, "unit": "lb"}, "en"
    )
    assert "2 pounds" in response
    (grown,) = data.garden.plants
    assert grown.log[-1]["amount"] == pytest.approx(0.90718474)
    assert grown.log[-1]["unit"] == "kg"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_card_us_display_and_metric_save() -> None:
    """Exercise field rendering, service events and weather together in the JS card."""
    frontend = Path(__file__).parent.parent / "custom_components/moestuin/frontend"
    script = r"""
      import assert from "node:assert/strict";
      const classes = {};
      globalThis.HTMLElement = class { attachShadow() {} };
      globalThis.customElements = { get: (name) => classes[name], define: (name, cls) => { classes[name] = cls; } };
      globalThis.window = {};
      await import(`${process.argv[1]}/moestuin-card.js`);
      const { displayUnits, metricHarvest, readLength, splitLength } = await import(`${process.argv[1]}/moestuin-units.js`);
      const card = new classes["moestuin-card"]();
      const calls = [];
      card._render = () => {};
      card._hass = {
        config: { unit_system: { length: "mi" } }, locale: { language: "en-US" }, states: {},
        callService(domain, service, data) { calls.push({ domain, service, data }); },
      };
      const units = displayUnits(card._hass);
      assert.equal(units.area(10), "108 ft²");
      assert.equal(units.spacing(30.48, 60.96), "12 × 24 in");
      assert.equal(units.watering(25.4), "1 in");
      assert.equal(units.weight(0.45359237, "kg"), "1 lb");
      assert.equal(units.tip("Earth up at 15 to 20 cm. Sow at 20 to 28°C."), "Earth up at 5.9 to 7.9 in. Sow at 68 to 82 °F.");
      assert.deepEqual(metricHarvest(2, "lb"), {amount: 0.90718474, unit: "kg"});
      for (let cm = 10; cm <= 100000; cm++) {
        const [ft, inches] = splitLength(cm);
        assert.ok(inches < 12);
        const root = { querySelector: (id) => ({ value: String(id.endsWith("-ft") ? ft : inches) }) };
        assert.equal(readLength(root, "test", true), cm);
      }
      card._ids = {};
      card._bedSel = "bed1";
      card._plan = () => ({ plants: [], beds: [{ id: "bed1", name: "Bed", width: 122, length: 244, x: 0, y: 0 }], size: { width: 1000, length: 600 } });
      card._state = (key) => key === "weather_today" ? { state: "68", attributes: {
        condition: "rainy", unit_of_measurement: "°F", high: 20, low: -2, precipitation: 25.4,
        forecast: [{ date: "2027-05-16", condition: "rainy", temperature: 20, templow: -2, precipitation: 12.7 }],
      } } : key === "frost_warning" ? { state: "on", attributes: { lowest_temperature: -2 } } : undefined;
      const weather = card._render_today();
      assert.match(weather, /<div class="temp">68 °F<\/div>/);
      assert.match(weather, /↑ 68 °F\s+↓ 28 °F\s+·\s+1 in/);
      assert.match(weather, /❄️ 28 °F/);
      assert.match(weather, /0\.5 in/);
      const plan = card._render_plan();
      const inputs = Object.fromEntries([...plan.matchAll(/<input[^>]*id="([^"]+)"[^>]*value="([^"]*)"/g)]
        .map(([, id, value]) => [`#${id}`, { value, addEventListener() {} }]));
      assert.equal(inputs["#bed-width-ft"].value, "4");
      assert.equal(inputs["#bed-width-in"].value, "0");
      assert.equal(inputs["#bed-length-ft"].value, "8");
      const handlers = {};
      const nodes = {
        ...inputs, "#plan-svg": { querySelectorAll: () => [] },
        ...Object.fromEntries(["#bed-save", "#plan-save"].map((id) => [id, { addEventListener: (event, fn) => { handlers[id] = fn; } }])),
      };
      card.shadowRoot = { querySelector: (id) => nodes[id], querySelectorAll: () => [] };
      card._wirePlan();
      handlers["#bed-save"]();
      assert.deepEqual(calls[0], { domain: "moestuin", service: "save_bed", data: {
        bed_id: "bed1", name: "Bed", width: 122, length: 244, moisture_entity: "", valve_entity: "",
      } });
      inputs["#plan-w-ft"].value = "20";
      inputs["#plan-w-in"].value = "6";
      handlers["#plan-save"]();
      assert.equal(calls[1].service, "set_plan");
      assert.deepEqual(calls[1].data, { width: 625, length: 600 });
      await card._log("Tomato", "harvest", "2027-05-16");
      card._amount = "8";
      card._unit = "oz";
      await card._log("Tomato", "harvest", "2027-05-16");
      assert.equal(calls.at(-1).data.unit, "g");
      assert.ok(Math.abs(calls.at(-1).data.amount - 226.796185) < 1e-9);
      card._hass.config.unit_system.length = "km";
      assert.match(card._render_plan(), /id="bed-width"[^>]*value="122"/);
      assert.match(card._render_today(), /<div class="temp">20 °C<\/div>/);
      assert.match(card._render_today(), /25 mm/);
    """
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script, frontend.as_uri()],
        text=True, capture_output=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
