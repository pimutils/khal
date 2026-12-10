import datetime as dt
from textwrap import dedent

import pytest
from freezegun import freeze_time

from khal import exceptions
from khal.controllers import import_ics, khal_list, start_end_from_daterange
from khal.khalendar.vdir import Item

from . import utils
from .utils import _get_text

today = dt.date.today()
yesterday = today - dt.timedelta(days=1)
tomorrow = today + dt.timedelta(days=1)

event_allday_template = """BEGIN:VEVENT
SEQUENCE:0
UID:uid3@host1.com
DTSTART;VALUE=DATE:{}
DTEND;VALUE=DATE:{}
SUMMARY:a meeting
DESCRIPTION:short description
LOCATION:LDB Lobby
END:VEVENT"""

event_today = event_allday_template.format(today.strftime("%Y%m%d"), tomorrow.strftime("%Y%m%d"))
item_today = Item(event_today)

event_format = "{calendar-color}{start-end-time-style:16} {title}"
event_format += "{repeat-symbol}{description-separator}{description}{calendar-color}"

conf = {
    "locale": utils.LOCALE_BERLIN,
    "default": {"timedelta": dt.timedelta(days=2), "show_all_days": False},
}


class TestGetAgenda:
    def test_new_event(self, coll_vdirs):
        coll, _vdirs = coll_vdirs
        event = coll.create_event_from_ics(event_today, utils.cal1)
        coll.insert(event)
        assert ["                 a meeting :: short description\x1b[0m"] == khal_list(
            coll, [], conf, agenda_format=event_format, day_format=""
        )

    def test_new_event_day_format(self, coll_vdirs):
        coll, _vdirs = coll_vdirs
        event = coll.create_event_from_ics(event_today, utils.cal1)
        coll.insert(event)
        assert [
            "Today\x1b[0m",
            "                 a meeting :: short description\x1b[0m",
        ] == khal_list(coll, [], conf, agenda_format=event_format, day_format="{name}")

    def test_agenda_default_day_format(self, coll_vdirs):
        with freeze_time("2016-04-10 12:33"):
            today = dt.date.today()
            event_today = event_allday_template.format(
                today.strftime("%Y%m%d"), tomorrow.strftime("%Y%m%d")
            )
            coll, _vdirs = coll_vdirs
            event = coll.create_event_from_ics(event_today, utils.cal1)
            coll.insert(event)
            out = khal_list(coll, conf=conf, agenda_format=event_format, datepoint=[])
            assert [
                "\x1b[1m10.04.2016 12:33\x1b[0m\x1b[0m",
                "↦                a meeting :: short description\x1b[0m",
            ] == out

    def test_agenda_fail(self, coll_vdirs):
        with freeze_time("2016-04-10 12:33"):
            coll, _vdirs = coll_vdirs
            with pytest.raises(exceptions.FatalError):
                khal_list(coll, conf=conf, agenda_format=event_format, datepoint=["xyz"])
            with pytest.raises(exceptions.FatalError):
                khal_list(coll, conf=conf, agenda_format=event_format, datepoint=["today"])

    def test_empty_recurrence(self, coll_vdirs):
        coll, _vidrs = coll_vdirs
        coll.insert(
            coll.create_event_from_ics(
                dedent(
                    "BEGIN:VEVENT\r\n"
                    "UID:no_recurrences\r\n"
                    "SUMMARY:No recurrences\r\n"
                    "RRULE:FREQ=DAILY;COUNT=2;INTERVAL=1\r\n"
                    "EXDATE:20110908T130000\r\n"
                    "EXDATE:20110909T130000\r\n"
                    "DTSTART:20110908T130000\r\n"
                    "DTEND:20110908T170000\r\n"
                    "END:VEVENT\r\n"
                ),
                utils.cal1,
            )
        )
        assert (
            "\n".join(
                khal_list(coll, [], conf, agenda_format=event_format, day_format="{name}")
            ).lower()
            == ""
        )


class TestImport:
    def test_import(self, coll_vdirs):
        coll, _vdirs = coll_vdirs
        view = {"event_format": "{title}"}
        conf = {"locale": utils.LOCALE_BERLIN, "view": view}
        import_ics(coll, conf, _get_text("event_rrule_recuid"), batch=True)
        start_date = utils.BERLIN.localize(dt.datetime(2014, 4, 30))
        end_date = utils.BERLIN.localize(dt.datetime(2014, 9, 26))
        events = list(coll.get_localized(start_date, end_date))
        assert len(events) == 6
        events = sorted(events)
        assert events[1].start_local == utils.BERLIN.localize(dt.datetime(2014, 7, 7, 9, 0))
        assert utils.BERLIN.localize(dt.datetime(2014, 7, 14, 7, 0)) in [ev.start for ev in events]

        import_ics(coll, conf, _get_text("event_rrule_recuid_update"), batch=True)
        events = list(coll.get_localized(start_date, end_date))
        for ev in events:
            print(ev.start)
            assert ev.calendar == "foobar"
        assert len(events) == 5
        assert utils.BERLIN.localize(dt.datetime(2014, 7, 14, 7, 0)) not in [
            ev.start_local for ev in events
        ]

    def test_import_cancel_one_instance(self, coll_vdirs):
        """importing a cancellation of one instance keeps the rest of the series (#1466)"""
        coll, _vdirs = coll_vdirs
        view = {"event_format": "{title}"}
        conf = {"locale": utils.LOCALE_BERLIN, "view": view}
        start_date = utils.BERLIN.localize(dt.datetime(2014, 4, 30))
        end_date = utils.BERLIN.localize(dt.datetime(2014, 9, 26))
        import_ics(coll, conf, _get_text("event_rrule_recuid"), batch=True)
        assert len(list(coll.get_localized(start_date, end_date))) == 6

        import_ics(coll, conf, _get_text("event_rrule_recuid_cancel_one"), batch=True)
        events = sorted(coll.get_localized(start_date, end_date))
        assert len(events) == 6
        cancelled = [ev for ev in events if ev.status == "CANCELLED"]
        assert [ev.start_local for ev in cancelled] == [
            utils.BERLIN.localize(dt.datetime(2014, 7, 14, 7, 0))
        ]
        # the instance moved by the original import is still there
        assert events[1].start_local == utils.BERLIN.localize(dt.datetime(2014, 7, 7, 9, 0))

        # importing the same cancellation again does not duplicate the instance
        import_ics(coll, conf, _get_text("event_rrule_recuid_cancel_one"), batch=True)
        assert len(list(coll.get_localized(start_date, end_date))) == 6

    def test_import_instance_other_recurrence_id_form(self, coll_vdirs):
        """an instance replaces the stored one for the same moment, however
        RECURRENCE-ID is written (stored in UTC, imported with a TZID)"""
        coll, vdirs = coll_vdirs
        view = {"event_format": "{title}"}
        conf = {"locale": utils.LOCALE_BERLIN, "view": view}
        start_date = utils.BERLIN.localize(dt.datetime(2014, 4, 30))
        end_date = utils.BERLIN.localize(dt.datetime(2014, 9, 26))
        import_ics(coll, conf, _get_text("event_rrule_recuid"), batch=True)
        instance = _get_text("event_rrule_recuid_cancel_one").replace(
            "RECURRENCE-ID;TZID=Europe/Berlin:20140714T070000",
            "RECURRENCE-ID;TZID=Europe/Berlin:20140707T070000",
        )
        import_ics(coll, conf, instance, batch=True)

        events = sorted(coll.get_localized(start_date, end_date))
        assert len(events) == 6
        # the instance of 2014-07-07, stored as moved to 9:00, is now the cancelled one
        assert [ev.start_local for ev in events if ev.status == "CANCELLED"] == [
            utils.BERLIN.localize(dt.datetime(2014, 7, 14, 7, 0))
        ]
        assert utils.BERLIN.localize(dt.datetime(2014, 7, 7, 9, 0)) not in [
            ev.start_local for ev in events
        ]
        (item,) = vdirs[utils.cal1].list()
        stored = vdirs[utils.cal1].get(item[0])[0].raw
        assert stored.count("BEGIN:VEVENT") == 2
        assert stored.count("RRULE:") == 1

    def test_import_instance_no_master(self, coll_vdirs):
        """importing an instance again works when no master event is stored"""
        coll, vdirs = coll_vdirs
        view = {"event_format": "{title}"}
        conf = {"locale": utils.LOCALE_BERLIN, "view": view}
        instance = _get_text("event_dt_recuid_no_master")
        import_ics(coll, conf, instance, batch=True)
        import_ics(coll, conf, instance.replace("Infrastructure", "Changed"), batch=True)
        other = instance.replace("20170329T16", "20170405T16")
        import_ics(coll, conf, other, batch=True)

        events = sorted(coll.get_floating(dt.datetime(2017, 3, 1), dt.datetime(2017, 5, 1)))
        assert [(ev.start, ev.summary) for ev in events] == [
            (dt.datetime(2017, 3, 29, 16, 0), "Changed Planning"),
            (dt.datetime(2017, 4, 5, 16, 0), "Infrastructure Planning"),
        ]
        (item,) = vdirs[utils.cal1].list()
        assert vdirs[utils.cal1].get(item[0])[0].raw.count("BEGIN:VEVENT") == 2

    def test_mix_datetime_types(self, coll_vdirs):
        """
        Test importing events with mixed tz-aware and tz-naive datetimes.
        """
        coll, _vdirs = coll_vdirs
        view = {"event_format": "{title}"}
        import_ics(
            coll,
            {"locale": utils.LOCALE_BERLIN, "view": view},
            _get_text("event_dt_mixed_awareness"),
            batch=True,
        )
        start_date = utils.BERLIN.localize(dt.datetime(2015, 5, 29))
        end_date = utils.BERLIN.localize(dt.datetime(2015, 6, 3))
        events = list(coll.get_localized(start_date, end_date))
        assert len(events) == 2
        events = sorted(events)
        assert events[0].start_local == utils.BERLIN.localize(dt.datetime(2015, 5, 30, 12, 0))
        assert events[0].end_local == utils.BERLIN.localize(dt.datetime(2015, 5, 30, 16, 0))
        assert events[1].start_local == utils.BERLIN.localize(dt.datetime(2015, 6, 2, 12, 0))
        assert events[1].end_local == utils.BERLIN.localize(dt.datetime(2015, 6, 2, 16, 0))


def test_start_end():
    with freeze_time("2016-04-10"):
        start = dt.datetime(2016, 4, 10, 0, 0)
        end = dt.datetime(2016, 4, 11, 0, 0)
        assert (start, end) == start_end_from_daterange(("today",), locale=utils.LOCALE_BERLIN)


def test_start_end_default_delta():
    with freeze_time("2016-04-10"):
        start = dt.datetime(2016, 4, 10, 0, 0)
        end = dt.datetime(2016, 4, 11, 0, 0)
        assert (start, end) == start_end_from_daterange(("today",), utils.LOCALE_BERLIN)


def test_start_end_delta():
    with freeze_time("2016-04-10"):
        start = dt.datetime(2016, 4, 10, 0, 0)
        end = dt.datetime(2016, 4, 12, 0, 0)
        assert (start, end) == start_end_from_daterange(("today", "2d"), utils.LOCALE_BERLIN)


def test_start_end_empty():
    with freeze_time("2016-04-10"):
        start = dt.datetime(2016, 4, 10, 0, 0)
        end = dt.datetime(2016, 4, 11, 0, 0)
        assert (start, end) == start_end_from_daterange([], utils.LOCALE_BERLIN)


def test_start_end_empty_default():
    with freeze_time("2016-04-10"):
        start = dt.datetime(2016, 4, 10, 0, 0)
        end = dt.datetime(2016, 4, 13, 0, 0)
        assert (start, end) == start_end_from_daterange(
            [],
            utils.LOCALE_BERLIN,
            default_timedelta_date=dt.timedelta(days=3),
            default_timedelta_datetime=dt.timedelta(hours=1),
        )
