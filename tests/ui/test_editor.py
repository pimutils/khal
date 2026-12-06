import datetime as dt
from types import SimpleNamespace

import icalendar

from khal.icalendar import new_vevent
from khal.khalendar.event import Event
from khal.ui.calendarwidget import CalendarWidget
from khal.ui.editor import EventEditor, RecurrenceEditor, StartEndEditor
from tests.utils import BERLIN, LOCALE_BERLIN

from .canvas_render import CanvasTranslator

CONF = {"locale": LOCALE_BERLIN, "keybindings": {}, "view": {"monthdisplay": "firstday"}}

START = BERLIN.localize(dt.datetime(2015, 4, 26, 22, 23))
END = BERLIN.localize(dt.datetime(2015, 4, 27, 23, 23))

palette = {
    "date header focused": "blue",
    "date header": "green",
    "default": "black",
    "edit focused": "red",
    "edit": "blue",
}


def test_popup(monkeypatch):
    """making sure the popup calendar gets callend with the right inital value

    #405
    """

    calls = []
    original_init = CalendarWidget.__init__

    # record the arguments, but still build a real widget, urwid >= 5.2's
    # LineBox needs a fully initialized widget to wrap
    def spy_init(self, *args, **kwargs):
        calls.append(kwargs)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(CalendarWidget, "__init__", spy_init)
    see = StartEndEditor(START, END, CONF)
    see.widgets.startdate.keypress((22,), "enter")
    assert calls[-1]["initial"] == dt.date(2015, 4, 26)
    see.widgets.enddate.keypress((22,), "enter")
    assert calls[-1]["initial"] == dt.date(2015, 4, 27)


def test_check_understood_rrule():
    assert RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;BYDAY=1SU")
    )
    assert RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;BYMONTHDAY=1")
    )
    assert RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;BYDAY=TH;BYSETPOS=1")
    )
    assert RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;BYDAY=TU,TH;BYSETPOS=1")
    )
    assert RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR,SA,SU;BYSETPOS=1")
    )
    assert RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;INTERVAL=2;BYDAY=WE,SU,MO,TH,FR,TU,SA;BYSETPOS=1")
    )
    assert RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;INTERVAL=2;BYDAY=WE,MO,TH,FR,TU,SA;BYSETPOS=1")
    )
    assert not RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;BYDAY=-1SU")
    )
    assert not RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;BYDAY=TH;BYMONTHDAY=1,2,3,4,5,6,7")
    )
    assert not RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;BYDAY=TH;BYMONTHDAY=-1")
    )
    assert not RecurrenceEditor.check_understood_rrule(
        icalendar.vRecur.from_ical("FREQ=MONTHLY;BYDAY=TH;BYSETPOS=3")
    )


def test_editor():
    """test for the issue in #666"""
    editor = StartEndEditor(
        BERLIN.localize(dt.datetime(2017, 10, 2, 13)),
        BERLIN.localize(dt.datetime(2017, 10, 4, 18)),
        conf=CONF,
    )
    assert editor.startdt == BERLIN.localize(dt.datetime(2017, 10, 2, 13))
    assert editor.enddt == BERLIN.localize(dt.datetime(2017, 10, 4, 18))
    assert editor.changed is False
    for _ in range(3):
        editor.keypress((10,), "tab")
    for _ in range(3):
        editor.keypress((10,), "shift tab")
    assert editor.startdt == BERLIN.localize(dt.datetime(2017, 10, 2, 13))
    assert editor.enddt == BERLIN.localize(dt.datetime(2017, 10, 4, 18))
    assert editor.changed is False


def test_convert_to_date():
    """test for the issue in #666"""
    editor = StartEndEditor(
        BERLIN.localize(dt.datetime(2017, 10, 2, 13)),
        BERLIN.localize(dt.datetime(2017, 10, 4, 18)),
        conf=CONF,
    )
    canvas = editor.render((50,), False)
    assert CanvasTranslator(canvas, palette).transform() == (
        "[ ] Allday\nFrom: \x1b[34m02.10.2017\x1b[0m \x1b[34m13:00 \x1b[0m\n"
        "To:   \x1b[34m04.10.2017\x1b[0m \x1b[34m18:00 \x1b[0m\n"
    )

    assert editor.startdt == BERLIN.localize(dt.datetime(2017, 10, 2, 13))
    assert editor.enddt == BERLIN.localize(dt.datetime(2017, 10, 4, 18))
    assert editor.changed is False
    assert editor.allday is False

    # set to all day event
    editor.keypress((10,), "shift tab")
    editor.keypress((10,), " ")
    for _ in range(3):
        editor.keypress((10,), "tab")
    for _ in range(3):
        editor.keypress((10,), "shift tab")

    canvas = editor.render((50,), True)
    assert CanvasTranslator(canvas, palette).transform() == (
        "[X] Allday\nFrom: \x1b[34m02.10.2017\x1b[0m  \nTo:   \x1b[34m04.10.2017\x1b[0m  \n"
    )

    assert editor.changed is True
    assert editor.allday is True
    assert editor.startdt == dt.date(2017, 10, 2)
    assert editor.enddt == dt.date(2017, 10, 4)


def _event_editor(allday):
    if allday:
        vevent = new_vevent(
            LOCALE_BERLIN, dt.date(2026, 12, 7), dt.date(2026, 12, 8), "x", allday=True
        )
    else:
        vevent = new_vevent(
            LOCALE_BERLIN,
            dt.datetime(2026, 12, 7, 10),
            dt.datetime(2026, 12, 7, 11),
            "x",
            timezone=BERLIN,
        )
    event = Event.fromVEvents([vevent], calendar="home", locale=LOCALE_BERLIN)
    conf = dict(CONF)
    conf["default"] = {
        "default_event_alarm": dt.timedelta(0),
        "default_dayevent_alarm": dt.timedelta(0),
    }
    pane = SimpleNamespace(
        _conf=conf,
        collection=SimpleNamespace(
            _calendars={"home": {"name": "home", "color": "", "readonly": False}},
            writable_names=["home"],
        ),
        eventscolumn=SimpleNamespace(
            original_widget=SimpleNamespace(set_focus_date=lambda date: None)
        ),
    )
    return EventEditor(pane, event)


def _repeat_until(editor):
    editor.recurrenceeditor.repeat_box.set_state(True)
    editor.recurrenceeditor.until_choice.original_widget.active = "Until"
    return editor.recurrenceeditor.active["until"]


def test_recurrence_until_type_after_start_date_change():
    """UNTIL must have the same value type as DTSTART (RFC 5545), #1522"""
    editor = _event_editor(allday=False)
    editor.startendeditor._start_date_change(dt.date(2026, 12, 8))
    assert isinstance(editor.startendeditor.startdt, dt.datetime)
    until = _repeat_until(editor)
    assert isinstance(until, dt.datetime)
    assert until.time() == dt.time(10)


def test_recurrence_until_type_after_allday_toggle():
    """UNTIL must have the same value type as DTSTART (RFC 5545), #1522"""
    editor = _event_editor(allday=True)
    editor.startendeditor.toggle(None, False)
    assert isinstance(_repeat_until(editor), dt.datetime)

    editor = _event_editor(allday=False)
    editor.startendeditor.toggle(None, True)
    until = _repeat_until(editor)
    assert type(until) is dt.date
