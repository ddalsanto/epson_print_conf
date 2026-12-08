"""Bugs found in the upstream code, recorded as strict expected failures.

The fixes belong upstream: this fork does not change the core files. When
upstream fixes one, its test starts passing, pytest reports XPASS as a
failure (strict), and the xfail marker can be removed.
"""

import pytest

import epson_print_conf
from epson_print_conf import EpsonPrinter


@pytest.mark.xfail(strict=True, reason=(
    "upstream bug: print_clean_nozzles always passes power_clean=False and "
    "has_alt_mode=None, ignoring its own arguments (the GUI's power clean "
    "choice is lost)"))
def test_print_clean_nozzles_passes_its_arguments(monkeypatch):
    calls = []

    class FakeEscp2:
        def clean_nozzles(self, group_index, power_clean=False,
                          has_alt_mode=None):
            calls.append((group_index, power_clean, has_alt_mode))
            return b"pattern"

    class FakeLpr:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def send(self, data):
            pass

    monkeypatch.setattr(epson_print_conf, "EpsonEscp2", FakeEscp2)
    monkeypatch.setattr(epson_print_conf, "LprClient", FakeLpr)
    printer = EpsonPrinter(hostname="192.0.2.1")
    assert printer.print_clean_nozzles(1, power_clean=True, has_alt_mode=3)
    assert calls == [(1, True, 3)]
