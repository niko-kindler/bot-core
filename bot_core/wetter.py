"""Wetter am Urlaubsort von Open-Meteo (kostenlos, ohne Schlüssel, CC BY 4.0).

Verschickt werden nur Ortsname und auf eine Nachkommastelle gerundete Koordinaten.
"""
import json
import urllib.parse
import urllib.request
from datetime import date, datetime
from zoneinfo import ZoneInfo

GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
WET_MM = 0.3  # ab hier pro Stunde lohnt sich eine Jacke
AWAKE = range(7, 22)
CODES = (
    (0, "klar"), (2, "leicht bewölkt"), (3, "bedeckt"), (48, "Nebel"), (57, "Nieselregen"),
    (67, "Regen"), (77, "Schnee"), (82, "Schauer"), (86, "Schneeschauer"), (99, "Gewitter"),
)


def _get(url: str, **params) -> dict:
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(f"{url}?{query}", headers={"User-Agent": "bot-core/1.0"})
    with urllib.request.urlopen(request, timeout=8) as response:
        return json.load(response)


def find_city(city: str, tz: ZoneInfo, get=_get) -> tuple[float, float] | None:
    """Grobe Koordinaten. Länder, Regionen und Orte in anderen Zeitzonen fallen raus."""
    if not city:
        return None
    now = datetime.now(tz)
    for hit in get(GEOCODING, name=city, count=5, language="de").get("results") or []:
        if str(hit.get("feature_code")).startswith(("PCL", "ADM")):
            continue
        if hit.get("timezone") and now.astimezone(ZoneInfo(hit["timezone"])).utcoffset() == now.utcoffset():
            return round(hit["latitude"], 1), round(hit["longitude"], 1)
    return None


def forecast(lat: float, lon: float, get=_get) -> dict:
    return get(FORECAST, latitude=lat, longitude=lon, timezone="auto", forecast_days=2,
               daily="temperature_2m_max,temperature_2m_min,apparent_temperature_max,weather_code",
               hourly="precipitation")


def describe_day(data: dict, day: date) -> str:
    daily, hourly = data["daily"], data["hourly"]
    if day.isoformat() not in daily["time"]:
        return ""
    n = daily["time"].index(day.isoformat())
    low, high, felt = (daily[k][n] for k in (
        "temperature_2m_min", "temperature_2m_max", "apparent_temperature_max"))
    code = daily["weather_code"][n]
    sky = next((name for top, name in CODES if code is not None and code <= top), "")
    wet = [h for h in AWAKE for t, mm in zip(hourly["time"], hourly["precipitation"])
           if t == f"{day.isoformat()}T{h:02}:00" and (mm or 0) >= WET_MM]
    if not wet and code is not None and code > 48:  # der Regen fällt nachts oder kaum messbar
        sky = "wechselhaft"
    text = ", ".join(filter(None, [sky, f"{low:.0f} bis {high:.0f} Grad"]))
    if felt is not None and felt >= high + 3:
        text += f", gefühlt bis {felt:.0f}"
    spans: list[list[int]] = []
    for hour in wet:
        if spans and hour == spans[-1][1]:
            spans[-1][1] = hour + 1
        else:
            spans.append([hour, hour + 1])
    if len(spans) > 2:
        return f"{text}, über den Tag immer wieder Regen"
    if spans:
        return f"{text}, Regen " + " und ".join(f"{a} bis {b} Uhr" for a, b in spans)
    return f"{text}, tagsüber trocken"
