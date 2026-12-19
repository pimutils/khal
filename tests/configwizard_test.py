import subprocess
import sys

import click
import pytest

from khal import configwizard
from khal.configwizard import get_collection_names_from_vdirs, validate_int
from khal.exceptions import FatalError


def test_validate_int():
    assert validate_int("3", 0, 3) == 3
    with pytest.raises(click.UsageError):
        validate_int("3", 0, 2)
    with pytest.raises(click.UsageError):
        validate_int("two", 0, 2)


def test_default_vdir(metavdirs):
    names = get_collection_names_from_vdirs([("found", f"{metavdirs}/**/", "discover")])
    assert names == [
        "my private calendar",
        "my calendar",
        "public",
        "home",
        "public1",
        "work",
        "cfgcolor",
        "cfgcolor_again",
        "cfgcolor_once_more",
        "dircolor",
        "singlecollection",
    ]


SHOWCONFIG_OUTPUT = """\
{
  "storages": [
    {
      "type": "filesystem",
      "path": "~/.local/share/calendars/home",
      "fileext": ".ics",
      "instance_name": "home_local"
    },
    {
      "type": "caldav",
      "url": "https://example.com/caldav/",
      "username": "foo",
      "instance_name": "home_remote"
    },
    {
      "type": "filesystem",
      "path": "~/.local/share/khal/calendars",
      "fileext": ".ics",
      "instance_name": "khal_pair_1_local"
    },
    {
      "type": "caldav",
      "url": "https://example.com/caldav/",
      "username": "foo",
      "instance_name": "khal_pair_1_remote"
    }
  ]
}
"""


@pytest.fixture
def vdirsyncer_not_importable(monkeypatch):
    """vdirsyncer is installed in another environment, e.g. by Homebrew"""
    monkeypatch.setitem(sys.modules, "vdirsyncer.cli", None)


def fake_run(returncode=0, stdout="", stderr=""):
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, returncode, stdout, stderr)

    return run, calls


def test_vdirs_from_vdirsyncer_command(monkeypatch, vdirsyncer_not_importable):
    run, calls = fake_run(stdout=SHOWCONFIG_OUTPUT)
    monkeypatch.setattr(configwizard, "run", run)
    assert configwizard.get_vdirs_from_vdirsyncer_config() == [
        ("home_local", "~/.local/share/calendars/home/*", "discover"),
        ("khal_pair_1_local", "~/.local/share/khal/calendars/*", "discover"),
    ]
    assert calls == [["vdirsyncer", "showconfig"]]


def test_pairno_from_vdirsyncer_command(monkeypatch, vdirsyncer_not_importable):
    monkeypatch.setattr(configwizard, "run", fake_run(stdout=SHOWCONFIG_OUTPUT)[0])
    assert configwizard.get_available_pairno() == 2


def test_vdirsyncer_command_fails(monkeypatch, capsys, vdirsyncer_not_importable):
    run, _ = fake_run(returncode=1, stderr="error: Unable to find configuration file.\n")
    monkeypatch.setattr(configwizard, "run", run)
    assert configwizard.get_vdirs_from_vdirsyncer_config() is None
    assert "Unable to find configuration file." in capsys.readouterr().out
    with pytest.raises(FatalError):
        configwizard.get_available_pairno()


def test_vdirsyncer_command_missing(monkeypatch, vdirsyncer_not_importable):
    def run(args, **kwargs):
        raise FileNotFoundError(args[0])

    monkeypatch.setattr(configwizard, "run", run)
    assert configwizard.get_vdirs_from_vdirsyncer_config() is None
    with pytest.raises(FatalError):
        configwizard.get_available_pairno()
