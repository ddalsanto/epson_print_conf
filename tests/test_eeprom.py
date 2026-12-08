"""EEPROM read/write, waste ink levels and waste reset on a simulated printer."""

from conftest import TEST_CONFIG, TEST_MODEL

RAW_RESET = TEST_CONFIG[TEST_MODEL]["raw_waste_reset"]


class TestRead:
    def test_single_address(self, make_printer):
        printer = make_printer(eeprom={0x30: 0x3B})
        assert printer.read_eeprom(0x30) == "3B"

    def test_list_keeps_order(self, make_printer):
        printer = make_printer(eeprom={1: 0x0A, 2: 0x0B, 3: 0x0C})
        assert printer.read_eeprom([3, 1, 2]) == ["0C", "0A", "0B"]

    def test_two_byte_address(self, make_printer):
        printer = make_printer(eeprom={0x0166: 0x0F})
        assert printer.read_eeprom(0x0166) == "0F"

    def test_wrong_read_key_gives_none(self, make_printer):
        printer = make_printer(eeprom={0x30: 0x3B}, device_read_key=[1, 1])
        assert printer.read_eeprom(0x30) is None

    def test_address_mismatch_gives_none(self, make_printer):
        printer = make_printer(eeprom={0x30: 0x3B}, wrong_address=True)
        assert printer.read_eeprom(0x30) is None

    def test_many_is_all_or_nothing(self, make_printer):
        printer = make_printer(eeprom={1: 1, 2: 2})
        assert printer.read_eeprom_many(range(1, 3)) == ["01", "02"]
        printer.wrong_address = True
        assert printer.read_eeprom_many([1, 2]) == [None]


class TestWrite:
    def test_write_changes_the_cell_and_reports_it(self, make_printer):
        printer = make_printer(eeprom={0x30: 0x10})
        report = []
        assert printer.write_eeprom(0x30, 0x20, report=report) is True
        assert printer.eeprom[0x30] == 0x20
        assert report == [(0x30, 0x10, 0x20, True)]

    def test_rewriting_the_same_value_reports_no_change(self, make_printer):
        printer = make_printer(eeprom={0x30: 0x20})
        report = []
        assert printer.write_eeprom(0x30, 0x20, report=report) is True
        assert report == [(0x30, 0x20, 0x20, False)]

    def test_refused_write_key_fails(self, make_printer):
        printer = make_printer(eeprom={0x30: 0x10}, device_write_key=b"Other123")
        assert printer.write_eeprom(0x30, 0x20) is False
        assert printer.eeprom[0x30] == 0x10

    def test_ok_without_change_is_detected_by_read_back(self, make_printer):
        printer = make_printer(eeprom={0x30: 0x10}, discard_writes=True)
        assert printer.write_eeprom(0x30, 0x20) is False

    def test_without_verification_ok_is_trusted(self, make_printer):
        printer = make_printer(
            eeprom={0x30: 0x10}, discard_writes=True, verify_writes=False)
        assert printer.write_eeprom(0x30, 0x20) is True

    def test_dry_run_never_writes(self, make_printer):
        printer = make_printer(eeprom={0x30: 0x10}, dry_run=True)
        assert printer.write_eeprom(0x30, 0x20) is True
        assert printer.writes == []
        assert printer.eeprom[0x30] == 0x10
        assert all(payload[2] == ord("A") for _, payload in printer.sent)

    def test_missing_write_key_fails_before_sending(self, make_printer):
        printer = make_printer()
        del printer.parm["write_key"]
        assert printer.write_eeprom(0x30, 0x20) is False
        assert printer.sent == []


class TestWasteInkLevels:
    def test_levels_are_little_endian_divided(self, make_printer):
        # main_waste oids [24, 25, 30] hold 0x002710 = 10000
        printer = make_printer(eeprom={24: 0x10, 25: 0x27, 30: 0x00})
        assert printer.get_waste_ink_levels() == {
            "main_waste": round(10000 / 73.5, 2),
            "borderless_waste": 0.0,
        }

    def test_third_waste_is_read_when_configured(self, make_printer):
        printer = make_printer(
            conf={"third_waste": {"oids": [252, 253], "divider": 13.0}},
            eeprom={252: 0x0D, 253: 0x00})
        assert printer.get_waste_ink_levels()["third_waste"] == 1.0

    def test_unreadable_counter_gives_none(self, make_printer):
        printer = make_printer(wrong_address=True)
        assert printer.get_waste_ink_levels() is None


class TestWasteReset:
    def test_raw_reset_writes_exactly_the_configured_cells(self, make_printer):
        eeprom = {oid: 0x55 for oid in RAW_RESET}
        printer = make_printer(eeprom=eeprom)
        assert printer.reset_waste_ink_levels() is True
        assert dict(printer.writes) == RAW_RESET
        assert {oid: printer.eeprom[oid] for oid in RAW_RESET} == RAW_RESET

    def test_without_raw_reset_waste_counters_are_zeroed(self, make_printer):
        printer = make_printer(eeprom={o: 0x11 for o in range(20, 40)})
        del printer.parm["raw_waste_reset"]
        assert printer.reset_waste_ink_levels() is True
        assert sorted(dict(printer.writes)) == [24, 25, 26, 27, 30, 34]
        assert set(dict(printer.writes).values()) == {0}

    def test_dry_run_sends_nothing(self, make_printer):
        printer = make_printer()
        assert printer.reset_waste_ink_levels(dry_run=True) is True
        assert printer.sent == []

    def test_commit_mask_is_applied_after_the_counters(self, make_printer):
        printer = make_printer(
            conf={"waste_reset_commit": {0x100: 0xFE}}, eeprom={0x100: 0x0F})
        assert printer.reset_waste_ink_levels() is True
        assert printer.eeprom[0x100] == 0x0E
        assert printer.writes[-1] == (0x100, 0x0E)

    def test_unreadable_commit_flag_stops_before_any_write(self, make_printer):
        printer = make_printer(
            conf={"waste_reset_commit": {0x100: 0xFE}}, wrong_address=True)
        assert printer.reset_waste_ink_levels() is False
        assert printer.writes == []

    def test_import_error_disables_the_reset(self, make_printer):
        printer = make_printer(conf={"waste_reset_commit_error": "unsupported"})
        assert printer.reset_waste_ink_levels() is False
        assert printer.sent == []

    def test_invalid_mask_data_is_refused(self, make_printer):
        printer = make_printer(conf={"waste_reset_commit": {0x100: 0x1FF}})
        assert printer.reset_waste_ink_levels() is False
        assert printer.sent == []

    def test_failed_write_stops_the_reset(self, make_printer):
        printer = make_printer(discard_writes=True,
                               eeprom={oid: 0x55 for oid in RAW_RESET})
        assert printer.reset_waste_ink_levels() is False
        assert len(printer.writes) == 1
