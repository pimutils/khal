import calendar
import datetime as dt

import pytest
from freezegun import freeze_time

from khal.ui.calendarwidget import CalendarWidget
from khal.utils import get_month_abbr_len

on_press: dict = {}

keybindings = {
    "today": ["T"],
    "left": ["left", "h", "backspace"],
    "up": ["up", "k"],
    "right": ["right", "l", " "],
    "down": ["down", "j"],
}


@pytest.mark.parametrize(
    "day_abbr",
    [("h", "k", "sze", "cs", "p", "szo", "v"), ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")],
    ids=["hungarian", "english"],
)
@pytest.mark.parametrize("firstweekday", [0, 6])
@pytest.mark.parametrize("weeknumbers", [False, "left", "right"])
def test_weekday_header_alignment(monkeypatch, day_abbr, firstweekday, weeknumbers):
    # Exercise the real padded formatweekheader output without requiring installed locales.
    monkeypatch.setattr(calendar, "day_abbr", day_abbr)
    frame = CalendarWidget(
        on_date_change=lambda _: None,
        keybindings=keybindings,
        firstweekday=firstweekday,
        weeknumbers=weeknumbers,
    )
    weekdays = day_abbr[firstweekday:] + day_abbr[:firstweekday]
    names = [name[:2].ljust(2) for name in weekdays]
    if weeknumbers == "right":
        names.append("#w")
    expected = " " * (get_month_abbr_len() + 1) + " ".join(names)
    header = next(iter(frame.render((len(expected), 8)).decoded_text))
    assert header == expected


def test_initial_focus_today():
    today = dt.date.today()
    frame = CalendarWidget(
        on_date_change=lambda _: None,
        keybindings=keybindings,
        on_press=on_press,
        weeknumbers="right",
    )
    assert frame.focus_date == today


def test_set_focus_date():
    today = dt.date.today()
    for diff in range(-10, 10, 1):
        frame = CalendarWidget(
            on_date_change=lambda _: None,
            keybindings=keybindings,
            on_press=on_press,
            weeknumbers="right",
        )
        day = today + dt.timedelta(days=diff)
        frame.set_focus_date(day)
        assert frame.focus_date == day


def test_set_focus_date_weekstart_6():
    with freeze_time("2016-04-10"):
        today = dt.date.today()
        for diff in range(-21, 21, 1):
            frame = CalendarWidget(
                on_date_change=lambda _: None,
                keybindings=keybindings,
                on_press=on_press,
                firstweekday=6,
                weeknumbers="right",
            )
            day = today + dt.timedelta(days=diff)
            frame.set_focus_date(day)
            assert frame.focus_date == day

    with freeze_time("2016-04-23"):
        today = dt.date.today()
        for diff in range(10):
            frame = CalendarWidget(
                on_date_change=lambda _: None,
                keybindings=keybindings,
                on_press=on_press,
                firstweekday=6,
                weeknumbers="right",
            )
            day = today + dt.timedelta(days=diff)
            frame.set_focus_date(day)
            assert frame.focus_date == day


def test_set_focus_far_future():
    future_date = dt.date.today() + dt.timedelta(days=1000)
    frame = CalendarWidget(
        on_date_change=lambda _: None,
        keybindings=keybindings,
        on_press=on_press,
        weeknumbers="right",
    )
    frame.set_focus_date(future_date)
    assert frame.focus_date == future_date


def test_set_focus_far_past():
    future_date = dt.date.today() - dt.timedelta(days=1000)
    frame = CalendarWidget(
        on_date_change=lambda _: None,
        keybindings=keybindings,
        on_press=on_press,
        weeknumbers="right",
    )
    frame.set_focus_date(future_date)
    assert frame.focus_date == future_date


def _focused_dates(frame):
    """return the dates whose Date widget currently carries the focus style"""
    focused = set()
    for row in frame.walker:
        for column in range(1, 8):
            date_widget = row[column]
            if (date_widget.halves[0].attr_map.get(None) or "").endswith("focus"):
                focused.add(date_widget.date)
    return focused


@freeze_time("2016-04-10")
def test_mouse_wheel_scroll_unhighlights_previous_date():
    """#1415: scrolling with the mouse wheel must move the focus highlight
    instead of leaving a trail of highlighted dates behind."""
    changes = []
    frame = CalendarWidget(
        on_date_change=changes.append,
        keybindings=keybindings,
        on_press=on_press,
        weeknumbers="right",
    )
    frame.render((30, 12), focus=True)
    today = dt.date.today()
    assert _focused_dates(frame) == {today}

    # urwid delivers wheel notches as mouse press events with button 5 (down)
    frame.box.mouse_event((30, 11), "mouse press", 5, 5, 2, True)
    frame.render((30, 12), focus=True)
    assert frame.focus_date == today + dt.timedelta(days=7)
    assert changes[-1] == frame.focus_date
    assert _focused_dates(frame) == {frame.focus_date}

    # scrolling further down keeps exactly one date highlighted
    frame.box.mouse_event((30, 11), "mouse press", 5, 5, 2, True)
    frame.render((30, 12), focus=True)
    assert frame.focus_date == today + dt.timedelta(days=14)
    assert _focused_dates(frame) == {frame.focus_date}

    # and scrolling back up (button 4) does not leave the old date highlighted
    frame.box.mouse_event((30, 11), "mouse press", 4, 5, 2, True)
    frame.render((30, 12), focus=True)
    assert frame.focus_date == today + dt.timedelta(days=7)
    assert _focused_dates(frame) == {frame.focus_date}
