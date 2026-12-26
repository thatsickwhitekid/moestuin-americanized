"""Format garden measurements for display without changing the metric data model."""

from dataclasses import dataclass
import re

from homeassistant.const import UnitOfTemperature
from homeassistant.util.unit_conversion import TemperatureConverter

CM_PER_IN = 2.54
MM_PER_IN = 25.4
KG_PER_LB = 0.45359237
G_PER_OZ = KG_PER_LB * 1000 / 16
_TIP_MEASURE = re.compile(
    r"(?<![\w.,])(-?\d+(?:[.,]\d+)?)(?:(\s*(?:to|tot|à|bis|[-–])\s*)(-?\d+(?:[.,]\d+)?))?\s*(°C|cm|mm)\b"
)


@dataclass(frozen=True, slots=True)
class DisplayUnits:
    """Measurements displayed using Home Assistant's selected unit system."""

    us: bool = False

    @property
    def temperature_unit(self) -> UnitOfTemperature:
        """Return the display temperature unit."""
        return UnitOfTemperature.FAHRENHEIT if self.us else UnitOfTemperature.CELSIUS

    def temperature(self, celsius: float, *, whole: bool = False) -> str:
        """Return the temperature's number, for use in localized text."""
        converted = TemperatureConverter.convert(celsius, UnitOfTemperature.CELSIUS, self.temperature_unit)
        if whole:
            return f"{converted:.0f}"
        return f"{converted:.1f}".removesuffix(".0") if self.us else f"{converted:g}"

    def rain(self, mm: float) -> str:
        """Format precipitation depth (also for water in litres per square metre)."""
        if self.us:
            return f"{mm / MM_PER_IN:.2f}".rstrip("0").rstrip(".") + " in"
        return f"{mm:.0f} mm"

    def spacing(self, cm: float) -> str:
        """Format up-close measurements such as plant spacing."""
        if self.us:
            return f"{cm / CM_PER_IN:.1f}".removesuffix(".0") + " in"
        return f"{cm:g} cm"

    def tip(self, text: str) -> str:
        """Localize numeric measurements in authored crop tips, not user notes."""
        if not self.us:
            return text

        def replace(match: re.Match[str]) -> str:
            amount, separator, end, unit = match.groups()

            def convert(value: str) -> str:
                n = float(value.replace(",", "."))
                if unit == "°C":
                    return self.temperature(n, whole=True)
                return f"{n / (CM_PER_IN if unit == 'cm' else MM_PER_IN):.1f}".removesuffix(".0")

            result = convert(amount) + (separator + convert(end) if end is not None else "")
            return f"{result} {'°F' if unit == '°C' else 'in'}"

        return _TIP_MEASURE.sub(replace, text)
