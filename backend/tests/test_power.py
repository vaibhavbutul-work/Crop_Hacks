from datetime import date, datetime

from paala import power

NIGHT = date(2023, 1, 15)


def test_night_slot_crossing_midnight():
    [w] = power.slots_for_night([{"start": "22:00", "end": "04:00"}], NIGHT)
    assert w.start == datetime(2023, 1, 15, 22, 0)
    assert w.end == datetime(2023, 1, 16, 4, 0)
    assert w.hours == 6


def test_early_morning_slot_belongs_to_next_day():
    [w] = power.slots_for_night([{"start": "02:00", "end": "05:00"}], NIGHT)
    assert w.start == datetime(2023, 1, 16, 2, 0)


def test_no_slots_means_always_available():
    [w] = power.slots_for_night(None, NIGHT)
    assert w.start <= datetime(2023, 1, 15, 16, 0) and w.end >= datetime(2023, 1, 16, 9, 0)


def test_fits_inside_slot_before_deadline():
    windows = power.slots_for_night([{"start": "22:00", "end": "04:00"}], NIGHT)
    w = power.fit_irrigation(windows, datetime(2023, 1, 15, 16), datetime(2023, 1, 16, 2), hours_needed=2)
    assert (w.start, w.end) == (datetime(2023, 1, 15, 22), datetime(2023, 1, 16, 0))


def test_partial_window_when_full_duration_does_not_fit():
    windows = power.slots_for_night([{"start": "23:00", "end": "05:00"}], NIGHT)
    w = power.fit_irrigation(windows, datetime(2023, 1, 15, 16), datetime(2023, 1, 16, 0, 30), hours_needed=3)
    assert w.hours == 1.5


def test_nothing_fits_when_power_comes_after_frost():
    windows = power.slots_for_night([{"start": "04:00", "end": "10:00"}], NIGHT)
    assert power.fit_irrigation(windows, datetime(2023, 1, 15, 16), datetime(2023, 1, 16, 2), hours_needed=2) is None


def test_picks_earliest_of_several_slots():
    windows = power.slots_for_night([{"start": "23:00", "end": "02:00"}, {"start": "17:00", "end": "20:00"}], NIGHT)
    w = power.fit_irrigation(windows, datetime(2023, 1, 15, 16), datetime(2023, 1, 16, 3), hours_needed=2)
    assert w.start == datetime(2023, 1, 15, 17)
