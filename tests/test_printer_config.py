"""Consistency checks of the built-in printer database (PRINTER_CONFIG).

These guard the models upstream adds over time: a malformed key or address
would otherwise only show up on a real printer.
"""

import pytest

from conftest import RAW_ALIASES, RAW_MODELS, RAW_SAME_AS
from epson_print_conf import EpsonPrinter

WASTE_KEYS = ["main_waste", "borderless_waste", "third_waste"]


def is_byte(value):
    return type(value) is int and 0 <= value <= 0xFF


def is_address(value):
    return type(value) is int and 0 <= value <= 0xFFFF


CONFIG = EpsonPrinter().PRINTER_CONFIG  # expanded: aliases and same-as
MODELS = sorted(EpsonPrinter().valid_printers)


def test_database_is_not_empty():
    assert len(MODELS) > 50


def test_same_as_targets_exist():
    missing = {n: t for n, t in RAW_SAME_AS.items() if t not in RAW_MODELS}
    assert missing == {}


def test_aliases_do_not_clash_with_models():
    clashes = {n: [a for a in aliases if a in RAW_MODELS]
               for n, aliases in RAW_ALIASES.items()}
    assert {n: a for n, a in clashes.items() if a} == {}


def test_each_alias_belongs_to_one_model():
    seen = {}
    for name, aliases in RAW_ALIASES.items():
        for alias in aliases:
            seen.setdefault(alias, []).append(name)
    assert {a: n for a, n in seen.items() if len(n) > 1} == {}


@pytest.mark.parametrize("model", MODELS)
def test_model_entry(model):
    parm = CONFIG[model]
    problems = []

    read_key = parm["read_key"]
    if len(read_key) != 2 or not all(is_byte(b) for b in read_key):
        problems.append(f"read_key {read_key!r}")

    if "write_key" in parm:
        key = parm["write_key"]
        if not isinstance(key, bytes) or len(key) != 8:
            problems.append(f"write_key {key!r}")

    for waste in WASTE_KEYS:
        if waste in parm:
            oids, divider = parm[waste]["oids"], parm[waste]["divider"]
            if not oids or not all(is_address(o) for o in oids):
                problems.append(f"{waste} oids {oids!r}")
            if not divider > 0:
                problems.append(f"{waste} divider {divider!r}")

    for oid, value in parm.get("raw_waste_reset", {}).items():
        if not is_address(oid) or not is_byte(value):
            problems.append(f"raw_waste_reset {oid!r}: {value!r}")

    for oid, mask in parm.get("waste_reset_commit", {}).items():
        if not is_address(oid) or not is_byte(mask):
            problems.append(f"waste_reset_commit {oid!r}: {mask!r}")

    for name, addresses in parm.get("stats", {}).items():
        if not all(is_address(a) for a in addresses):
            problems.append(f"stats {name!r}")

    if "serial_number" in parm:
        # One range, or a list of alternative ranges tried in turn by
        # get_serial_number (a plain list of addresses would be misread
        # as alternatives).
        serial = parm["serial_number"]
        ranges = [serial] if isinstance(serial, range) else serial
        if not isinstance(ranges, (list, tuple)) or not all(
            isinstance(r, range) and len(r) == 10
            and all(is_address(a) for a in r)
            for r in ranges
        ):
            problems.append(f"serial_number {serial!r}")

    assert problems == []
