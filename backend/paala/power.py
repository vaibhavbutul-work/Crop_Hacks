"""Fit protective actions into the hours a farmer actually has electricity (or canal water).

Farm power in many Indian states comes in rotating shifts, often at night. Advice like
"irrigate before 7 PM" is useless if the motor only runs 11 PM - 5 AM.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


@dataclass
class Window:
    start: datetime
    end: datetime

    @property
    def hours(self) -> float:
        return (self.end - self.start).total_seconds() / 3600.0


def _parse_hhmm(s: str) -> time:
    h, m = s.strip().split(":")
    return time(int(h) % 24, int(m))


def slots_for_night(slots: list[dict] | None, night_of: date) -> list[Window]:
    """Turn [{"start": "22:00", "end": "04:00"}, ...] into concrete windows for one night.

    A slot whose start is in the morning (before noon) is treated as belonging to the next
    calendar day, so "02:00-05:00" means early morning after `night_of`. None or [] means
    power is always available (diesel pump / solar / no restriction).
    """
    base = datetime.combine(night_of, time(0))
    if not slots:
        return [Window(base.replace(hour=12), base + timedelta(days=1, hours=12))]
    windows = []
    for slot in slots:
        st, en = _parse_hhmm(slot["start"]), _parse_hhmm(slot["end"])
        day = base if st.hour >= 12 else base + timedelta(days=1)
        start = datetime.combine(day.date(), st)
        end = datetime.combine(day.date(), en)
        if end <= start:
            end += timedelta(days=1)
        windows.append(Window(start, end))
    return sorted(windows, key=lambda w: w.start)


def fit_irrigation(
    windows: list[Window], earliest: datetime, deadline: datetime, hours_needed: float, min_useful_hours: float = 1.0
) -> Window | None:
    """Earliest irrigation window inside the power slots that finishes before `deadline`.

    Returns a shorter window (at least `min_useful_hours`) if the full duration doesn't fit,
    because a partly wet field still helps. Returns None if nothing useful fits.
    """
    best_partial: Window | None = None
    for w in windows:
        start = max(w.start, earliest)
        end = min(w.end, deadline)
        if end <= start:
            continue
        if (end - start).total_seconds() / 3600.0 >= hours_needed:
            return Window(start, start + timedelta(hours=hours_needed))
        candidate = Window(start, end)
        if candidate.hours >= min_useful_hours and (best_partial is None or candidate.hours > best_partial.hours):
            best_partial = candidate
    return best_partial
