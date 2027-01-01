"""Urlaub und Ortszeit: normalerweise Deutschland, unterwegs die Zone vor Ort."""
import re
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")


@dataclass(frozen=True)
class Trip:
    place: str
    start: datetime
    end: datetime  # ausschließlich
    tz: ZoneInfo
    lat: float | None = None
    lon: float | None = None


_trips: list[Trip] = []


def set_trips(trips: list[Trip]) -> None:
    _trips[:] = trips


def trip_at(when: datetime) -> Trip | None:
    return next((t for t in _trips if t.start <= when < t.end), None)


def to_local(when: datetime) -> datetime:
    trip = trip_at(when)
    return when.astimezone(trip.tz if trip else TZ)


def now_local() -> datetime:
    return to_local(datetime.now(TZ))


def on_day(day: date, clock: time) -> datetime:
    """Diese Uhrzeit an dem Ort, an dem der Nutzer dann ist."""
    for trip in _trips:
        when = datetime.combine(day, clock, trip.tz)
        if trip_at(when) == trip:
            return when
    return datetime.combine(day, clock, TZ)


def local_edge(trip: Trip, when: datetime) -> datetime:
    """Etappen wechseln um Mitternacht vor Ort, Reisen beginnen und enden in deutscher Zeit."""
    there = when.astimezone(trip.tz)
    return there if there.time() == time() else when.astimezone(TZ)


def cut(old: Trip, new: Trip) -> list[Trip]:
    """Was von einer Etappe übrig bleibt, wenn eine neue dazwischenkommt."""
    parts = [replace(old, end=min(old.end, new.start)), replace(old, start=max(old.start, new.end))]
    return [p for p in parts if p.start < p.end]


def parse_moment(value: str, last: bool = False) -> datetime:
    """'2026-12-30' oder '2026-12-30T14:00' in Ortszeit. Ein letzter Tag zählt ganz mit."""
    when = datetime.fromisoformat(value)
    if when.time() != time():  # Mitternacht meint den ganzen Tag
        return on_day(when.date(), when.time())
    return on_day(when.date() + timedelta(days=last), time())


_DATE = re.compile(
    r"[\s,;–-]*(?:\b(?:vom|von|ab|bis|zum)\s+){0,2}"
    r"\b(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2}(?!:|\d))?(?:,?\s+(\d{1,2}):(\d{2}))?(?:\s*uhr\b)?",
    re.IGNORECASE,
)


def trip_dates(text: str) -> int:
    return len(_DATE.findall(text))


def parse_trip(text: str, now: datetime) -> tuple[str, datetime, datetime]:
    """'Thailand, Bangkok, 10.02. bis 20.02.' -> (Ort, Beginn, Ende) in deutscher Zeit.
    Ohne Uhrzeit zählen beide Tage ganz mit."""
    dates = _DATE.findall(text)
    place = " ".join(_DATE.sub(" ", text).split()).strip(" ,;–-")[:80]
    if len(dates) != 2 or not place:
        raise ValueError("Ich brauche einen Ort, einen ersten und einen letzten Tag.")

    def moment(parts, year: int, last: bool) -> datetime:
        day, month, _, hour, minute = parts
        when = datetime(year, int(month), int(day), tzinfo=TZ)
        if hour:
            return when.replace(hour=int(hour), minute=int(minute))
        return when + timedelta(days=1) if last else when

    def years(parts, default: tuple[int, ...]) -> tuple[int, ...]:
        return (int(parts[2]) + (2000 if len(parts[2]) == 2 else 0),) if parts[2] else default

    this, valid = now.astimezone(TZ).year, False
    for first in years(dates[0], (this - 1, this, this + 1)):
        for second in years(dates[1], (first, first + 1)):
            try:
                start, end = moment(dates[0], first, False), moment(dates[1], second, True)
            except ValueError:  # z. B. 29.02. in diesem Jahr
                continue
            valid = True
            if start < end and end > now and end - start < timedelta(days=200):
                return place, start, end
    raise ValueError("Der Zeitraum ist schon vorbei oder ergibt keinen Sinn." if valid
                     else "Dieses Datum gibt es nicht.")
