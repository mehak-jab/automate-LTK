"""Shopping and seasonal calendar.

Fixed and rule-based dates (holidays, seasons, Black Friday) are computed for
any year. Dates that change every year and are announced by retailers (Prime
Day, LTK sale events, Nordstrom Anniversary Sale) live in
data/custom_events.csv so you can edit them without touching code.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from dateutil.easter import easter


@dataclass(frozen=True)
class Event:
    name: str
    date: date
    lead_days: int  # how many days before the date to start posting about it
    category: str  # holiday, sale, season, gifting
    hint: str = ""

    @property
    def window_start(self) -> date:
        return self.date - timedelta(days=self.lead_days)

    def is_active_between(self, start: date, end: date) -> bool:
        """True if the posting window [window_start, date] overlaps [start, end]."""
        return self.window_start <= end and self.date >= start


def nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """n-th weekday of a month (weekday: Monday=0). n=-1 means the last one."""
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    next_month = date(year + (month == 12), month % 12 + 1, 1)
    d = next_month - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


MON, THU, SUN = 0, 3, 6


def built_in_events(year: int) -> list[Event]:
    thanksgiving = nth_weekday(year, 11, THU, 4)
    return [
        Event("New Year reset", date(year, 1, 1), 14, "season", "organizing, fitness, home refresh"),
        Event("Valentine's Day", date(year, 2, 14), 21, "gifting", "gifts for him/her, date-night outfits"),
        Event("Presidents' Day sales", nth_weekday(year, 2, MON, 3), 7, "sale", "home and mattress deals"),
        Event("Spring refresh", date(year, 3, 20), 14, "season", "spring outfits, home refresh"),
        Event("Easter", easter(year), 21, "holiday", "Easter baskets, spring dresses"),
        Event("Mother's Day", nth_weekday(year, 5, SUN, 2), 21, "gifting", "gift guides for mom"),
        Event("Memorial Day sales", nth_weekday(year, 5, MON, -1), 10, "sale", "summer kickoff deals"),
        Event("Father's Day", nth_weekday(year, 6, SUN, 3), 21, "gifting", "gift guides for dad"),
        Event("Summer start", date(year, 6, 21), 14, "season", "swim, travel, patio"),
        Event("Fourth of July", date(year, 7, 4), 10, "holiday", "red white and blue, party hosting"),
        Event("Back to school", date(year, 8, 1), 21, "season", "kids, dorm, teacher outfits"),
        Event("Labor Day sales", nth_weekday(year, 9, MON, 1), 10, "sale", "end of summer deals"),
        Event("Fall start", date(year, 9, 22), 14, "season", "fall outfits, cozy home"),
        Event("Halloween", date(year, 10, 31), 21, "holiday", "costumes, decor"),
        Event("Holiday gift guides", date(year, 11, 1), 7, "gifting", "gift guides by person and price"),
        Event("Thanksgiving", thanksgiving, 14, "holiday", "hosting, table decor, outfits"),
        Event("Black Friday", thanksgiving + timedelta(days=1), 14, "sale", "best deals, wishlists"),
        Event("Small Business Saturday", thanksgiving + timedelta(days=2), 5, "sale", "small brands"),
        Event("Cyber Monday", thanksgiving + timedelta(days=4), 7, "sale", "online-only deals"),
        Event("Last-minute gifts", date(year, 12, 18), 5, "gifting", "fast shipping, gift cards"),
        Event("Christmas", date(year, 12, 25), 30, "holiday", "outfits, decor, stocking stuffers"),
    ]


def load_custom_events(path: Path) -> list[Event]:
    """Read data/custom_events.csv (columns: name,date,lead_days,category,hint)."""
    if not path.exists():
        return []
    events = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row.get("name") or row["name"].startswith("#"):
                continue
            events.append(
                Event(
                    name=row["name"].strip(),
                    date=date.fromisoformat(row["date"].strip()),
                    lead_days=int(row.get("lead_days") or 7),
                    category=(row.get("category") or "sale").strip(),
                    hint=(row.get("hint") or "").strip(),
                )
            )
    return events


def upcoming_events(
    start: date, days: int = 7, custom_events_path: Path | None = None
) -> list[Event]:
    """Events whose posting window overlaps the period [start, start + days]."""
    end = start + timedelta(days=days)
    candidates: list[Event] = []
    for year in {start.year, end.year, end.year + 1}:
        candidates += built_in_events(year)
    if custom_events_path:
        candidates += load_custom_events(custom_events_path)
    active = [e for e in candidates if e.is_active_between(start, end)]
    return sorted(active, key=lambda e: e.date)
