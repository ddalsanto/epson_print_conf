"""Encoding of keys and EPSON-CTRL commands, and model name parsing."""

import itertools

import pytest

from epson_print_conf import EpsonPrinter, get_printer_models


@pytest.fixture
def printer():
    return EpsonPrinter(
        conf_dict={"M": {"read_key": [25, 7], "write_key": b"Maribaya"}},
        replace_conf=True, model="M")


def ctrl_oid(*frame):
    return EpsonPrinter.EPSON_CTRL_TO_OID + "." + ".".join(map(str, frame))


class TestCaesar:
    def test_list_adds_one_to_each_byte(self, printer):
        assert printer.caesar(b"Ab", list=True) == [0x42, 0x63]

    def test_zero_byte_stays_zero(self, printer):
        assert printer.caesar(b"\x00a", list=True) == [0, 0x62]
        assert printer.caesar(b"\x00a", hex=True) == "00 62"
        assert printer.caesar(b"\x00a") == "0.98"

    def test_reverse_caesar_undoes_caesar(self, printer):
        encoded = bytes(printer.caesar(b"Maribaya", list=True))
        assert printer.reverse_caesar(encoded) == "Maribaya"


class TestCtrlOid:
    def test_frame_is_command_length_payload(self, printer):
        assert printer.epctrl_snmp_oid("ot", b"\x01\x01") == ctrl_oid(
            ord("o"), ord("t"), 2, 0, 1, 1)

    def test_int_and_list_payloads(self, printer):
        assert printer.epctrl_snmp_oid("ii", 5) == ctrl_oid(105, 105, 1, 0, 5)
        assert printer.epctrl_snmp_oid("ii", [1, 2]) == ctrl_oid(
            105, 105, 2, 0, 1, 2)

    def test_command_must_be_two_letters(self, printer):
        with pytest.raises(AssertionError):
            printer.epctrl_snmp_oid("abc", b"")


class TestEepromAddresses:
    def test_read_frame(self, printer):
        # read key, 'A', ~'A', rotated 'A', address low byte, high byte
        assert printer.eeprom_oid_read_address(0x1234) == ctrl_oid(
            124, 124, 7, 0, 25, 7, 65, 190, 160, 0x34, 0x12)

    def test_write_frame_carries_value_and_encoded_write_key(self, printer):
        key = printer.caesar(b"Maribaya", list=True)
        assert printer.eeprom_oid_write_address(0x30, 0xAB) == ctrl_oid(
            124, 124, 16, 0, 25, 7, 66, 189, 33, 0x30, 0, 0xAB, *key)

    def test_address_beyond_16_bits_is_refused(self, printer):
        assert printer.eeprom_oid_read_address(0x10000) is None
        assert printer.eeprom_oid_write_address(0x10000, 0) is None

    def test_no_model_is_refused(self):
        assert EpsonPrinter().eeprom_oid_read_address(0x30) is None

    def test_dry_run_turns_a_write_into_a_read(self):
        printer = EpsonPrinter(
            conf_dict={"M": {"read_key": [25, 7], "write_key": b"Maribaya"}},
            replace_conf=True, model="M", dry_run=True)
        assert printer.eeprom_oid_write_address(0x30, 0xAB) == (
            printer.eeprom_oid_read_address(0x30))


class TestGetPrinterModels:
    @pytest.mark.parametrize("name, expected", [
        ("XP-205", ["XP-205"]),
        ("EPSON XP-205 Series", ["XP-205"]),
        ("XP-200/205", ["XP-200", "XP-205"]),
        ("ET-2810/L3250", ["ET-2810", "L3250"]),
        ("Stylus Photo 1400", ["Stylus Photo 1400"]),
        ("Stylus Photo", ["Stylus Photo"]),
        ("EPSON Series", []),
    ])
    def test_names(self, name, expected):
        assert get_printer_models(name) == expected


class TestExpandPrinterConf:
    def test_alias_points_to_the_same_entry(self):
        conf = {"A": {"read_key": [1, 2], "alias": ["B", "C"]}}
        EpsonPrinter().expand_printer_conf(conf)
        assert set(conf) == {"A", "B", "C"}
        assert conf["B"] is conf["A"]
        assert "alias" not in conf["A"]

    def test_alias_does_not_replace_a_defined_model(self):
        conf = {"A": {"read_key": [1, 2], "alias": ["B"]},
                "B": {"read_key": [3, 4]}}
        EpsonPrinter().expand_printer_conf(conf)
        assert conf["B"] == {"read_key": [3, 4]}

    def test_same_as_inherits_and_overrides(self):
        conf = {"A": {"read_key": [1, 2], "write_key": b"k"},
                "B": {"same-as": "A", "read_key": [9, 9]}}
        EpsonPrinter().expand_printer_conf(conf)
        assert conf["B"]["write_key"] == b"k"
        assert conf["B"]["read_key"] == [9, 9]

    def test_itertools_values_become_lists(self):
        conf = {"A": {"stats": {"x": itertools.chain([1], [2])}}}
        EpsonPrinter().expand_printer_conf(conf)
        assert conf["A"]["stats"]["x"] == [1, 2]

    def test_conf_dict_merges_into_the_database(self):
        printer = EpsonPrinter(
            conf_dict={"NEW-1": {"read_key": [1, 2]}}, model="NEW-1")
        assert printer.parm == {"read_key": [1, 2]}
        assert "XP-205" in printer.valid_printers
