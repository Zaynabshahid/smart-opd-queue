// Minutes since midnight <-> "HH:MM"
export function clock(minutes) {
  const m = Math.round(minutes);
  return String(Math.floor(m / 60) % 24).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
}

export function toMinutes(hhmm) {
  if (!hhmm) return null;
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
}

export function mins(value) {
  if (value === null || value === undefined) return "-";
  if (value < 1) return "now";
  return Math.round(value) + " min";
}

export const PRIORITIES = [
  { level: 1, en: "Critical", ur: "انتہائی نازک" },
  { level: 2, en: "Urgent", ur: "فوری" },
  { level: 3, en: "Standard", ur: "عام" },
  { level: 4, en: "Routine", ur: "معمول" },
  { level: 5, en: "Follow up", ur: "فالو اپ" },
];

export function capitalise(text) {
  return text ? text[0].toUpperCase() + text.slice(1) : text;
}
