"""Feiertage, an denen der Bot sich von sich aus mit einem Gruß meldet."""
from datetime import date


def easter_sunday(year: int) -> date:
    """Ostersonntag nach der Gaußschen Osterformel (gregorianischer Kalender)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def holiday_name(day: date) -> str | None:
    """Name des Feiertags für den Morgengruß, an allen anderen Tagen None."""
    if (day.month, day.day) == (12, 25):
        return "Weihnachten"
    if (day.month, day.day) == (1, 1):
        return "Neujahr"
    if day == easter_sunday(day.year):
        return "Ostern"
    return None
