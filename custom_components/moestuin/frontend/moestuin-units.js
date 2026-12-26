// Display conversions only: service payloads and entity attributes keep their metric contract.
const CM_PER_IN = 2.54;
const CM_PER_FT = 12 * CM_PER_IN;
const KG_PER_LB = 0.45359237;
// Match the units used in authored crop tips, including ranges in supported languages.
const TIP_MEASURE = /(?<![\w.,])(-?\d+(?:[.,]\d+)?)(?:(\s*(?:to|tot|à|bis|[-–])\s*)(-?\d+(?:[.,]\d+)?))?\s*(°C|cm|mm)\b/g;

export const usesUSUnits = (hass) => hass?.config?.unit_system?.length === "mi";

export function displayUnits(hass) {
  const us = usesUSUnits(hass);
  const number = (value, digits = 0) => value.toLocaleString(hass?.locale?.language, { maximumFractionDigits: digits });
  const measure = (value, unit, digits = 0) => value == null || value === "" || !Number.isFinite(Number(value))
    ? "–" : `${number(Number(value), digits)} ${unit}`;
  const temp = (value) => us ? value * 9 / 5 + 32 : Number(value);
  const tempUnit = us ? "°F" : "°C";
  return {
    us,
    tip: (text) => us && text ? text.replace(TIP_MEASURE, (_, amount, separator, end, unit) => {
      const convert = (value) => {
        const n = Number(value.replace(",", "."));
        return number(unit === "°C" ? temp(n) : n / (unit === "cm" ? CM_PER_IN : 25.4), unit === "°C" ? 0 : 1);
      };
      return `${convert(amount)}${end === undefined ? "" : separator + convert(end)} ${unit === "°C" ? "°F" : "in"}`;
    }) : text,
    temperature: (value, from = "°C") => value == null || value === "" || !Number.isFinite(Number(value)) ? "–"
      : measure(from === tempUnit ? value : from === "°F" ? (value - 32) * 5 / 9 : temp(value), tempUnit),
    temperatureRange: (low, high) => `${number(temp(low))}–${number(temp(high))} ${tempUnit}`,
    rain: (mm) => measure(mm == null ? mm : us ? mm / 25.4 : mm, us ? "in" : "mm", us ? 2 : 0),
    spacing: (cm, row) => {
      const scale = us ? CM_PER_IN : 1;
      return `${number(cm / scale, us ? 1 : 0)}${row ? ` × ${number(row / scale, us ? 1 : 0)}` : ""} ${us ? "in" : "cm"}`;
    },
    area: (m2) => measure(us ? m2 / (CM_PER_FT / 100) ** 2 : m2, us ? "ft²" : "m²", us ? 0 : 1),
    length: (cm) => measure(us ? cm / CM_PER_FT : cm / 100, us ? "ft" : "m", 1),
    bedLength: (cm) => {
      if (!us) return measure(cm / 100, "m", 1);
      const [ft, inches] = splitLength(cm);
      return `${number(ft)} ft ${number(inches, 2)} in`;
    },
    depthRange: (low, high) => {
      const scale = us ? CM_PER_IN : 1;
      return `${number(low / scale, 1)}–${number(high / scale, 1)} ${us ? "in" : "cm"}`;
    },
    // A litre per square metre is a millimetre of water depth.
    watering: (litres) => measure(us ? litres / 25.4 : litres, us ? "in" : "l/m²", us ? 2 : 0),
    weight: (amount, unit, labels = {}) => {
      if (us && unit === "kg") return measure(amount / KG_PER_LB, "lb", 2);
      if (us && unit === "g") return measure(amount * 16 / (KG_PER_LB * 1000), "oz", 2);
      return measure(amount, labels[unit] || unit, 2);
    },
  };
}

export function metricHarvest(amount, unit) {
  if (unit === "lb") return { amount: amount * KG_PER_LB, unit: "kg" };
  if (unit === "oz") return { amount: amount * KG_PER_LB * 1000 / 16, unit: "g" };
  return { amount, unit };
}

export function splitLength(cm) {
  // Quarter inches preserve an exact round trip to whole centimetres while
  // showing common dimensions naturally (122 cm reads 4 ft, not 4 ft 0.03 in).
  const quarters = Math.round(cm / CM_PER_IN * 4);
  return [Math.floor(quarters / 48), (quarters % 48) / 4];
}

export function readLength(root, id, us, metricScale = 1) {
  const read = (suffix) => {
    const input = root.querySelector(`#${id}${suffix}`);
    return input.value === "" ? NaN : Number(input.value);
  };
  if (!us) return Math.round(read("") * metricScale);
  const feet = read("-ft");
  const inches = read("-in");
  if (feet < 0 || inches < 0 || !Number.isInteger(feet)) return NaN;
  return Math.round(feet * CM_PER_FT + inches * CM_PER_IN);
}
