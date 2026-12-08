"""ST2 status and cartridge reply parsing.

The byte samples are built from the format the parsers implement, not
captured from a printer: these tests record today's behaviour.
"""

import pytest

from epson_print_conf import EpsonPrinter


@pytest.fixture
def printer():
    return EpsonPrinter()


def st2(*elements, header=b"\x00@BDC ST2\r\n"):
    """An ST2 reply: header, little-endian body length, (type, len, data)."""
    body = b"".join(bytes([ftype, len(data)]) + data
                    for ftype, data in elements)
    return header + len(body).to_bytes(2, "little") + body


class TestStatusParser:
    def test_ready_status_and_ink_levels(self, printer):
        data = st2(
            (0x01, b"\x04"),
            (0x0F, bytes([3, 0x01, 0x00, 80, 0x03, 0x01, 45])),
        )
        result = printer.status_parser(data)
        assert result["ready"] is True
        assert result["status"][0] == 4
        assert result["ink_level"] == [
            (0x01, 0x00, "Black", "Black", 80),
            (0x03, 0x01, "Cyan", "Cyan", 45),
        ]

    def test_busy_status_is_not_ready(self, printer):
        assert printer.status_parser(st2((0x01, b"\x02")))["ready"] is False

    def test_unknown_codes_are_reported(self, printer):
        result = printer.status_parser(
            st2((0x04, b"\x10\xEE"), (0x7E, b"\x01")))
        assert result["warning_code"] == [
            "Ink low (Black or Yellow)", "unknown: 238"]
        assert result["unknown"] == [("0x7e", b"\x01")]

    def test_serial_and_paper_path(self, printer):
        result = printer.status_parser(
            st2((0x40, b"X3ABC12345"), (0x06, b"\x01\xff")))
        assert result["serial_number_info"] == "X3ABC12345"
        assert result["paper_path"] == "Cut sheet (Rear)"

    def test_header_without_leading_zero_is_realigned(self, printer):
        data = st2((0x01, b"\x04"), (0x02, b"\x00"), header=b"@BDC ST2\r\n")
        assert printer.status_parser(data)["ready"] is True

    def test_minimum_length_is_checked_before_realigning(self, printer):
        # 15 bytes: a valid one-element reply without the leading zero is
        # rejected as too short before the header is realigned.
        data = st2((0x01, b"\x04"), header=b"@BDC ST2\r\n")
        assert printer.status_parser(data) == "invalid packet"

    @pytest.mark.parametrize("data, error", [
        (b"short", "invalid packet"),
        (b"\x00" * 20, "printer status error (must start with BDC ST2...)"),
        (st2((0x01, b"\x04")) + b"\x00", "message error (invalid length)"),
    ])
    def test_malformed_packets(self, printer, data, error):
        assert printer.status_parser(data) == error

    def test_truncated_element(self, printer):
        body = bytes([0x01, 5, 0x04])  # declares 5 bytes, carries 1
        data = b"\x00@BDC ST2\r\n" + len(body).to_bytes(2, "little") + body
        assert printer.status_parser(data) == "invalid element length"


class TestCartridgeParser:
    def test_full_cartridge(self, printer):
        reply = (b"@BDC PS\r\nII:03;IC1:01;IQT:3A;PDY:18;PDM:05;"
                 b"SID:ABC ;LOG:EPSON ;\x0c")
        expected_color = printer.ink_color(1)
        assert printer.cartridge_parser([reply]) == [{
            "ink_color": expected_color,
            "ink_quantity": 0x3A,
            "production_year": 2024,
            "production_month": 5,
            "data": "ABC",
            "manufacturer": "EPSON",
        }]

    def test_year_after_80_is_last_century(self, printer):
        reply = b"@BDC PS\r\nII:03;PDY:5A;\x0c"
        assert printer.cartridge_parser([reply])[0]["production_year"] == 1990

    def test_no_information(self, printer):
        reply = b"@BDC PS\r\nII:00;\x0c"
        assert printer.cartridge_parser([reply]) == [
            {"Ink Information": "Not available"}]

    def test_unknown_information_type(self, printer):
        reply = b"@BDC PS\r\nII:07;\x0c"
        assert printer.cartridge_parser([reply]) == [
            {"Ink Information": "Unknown 07"}]

    def test_malformed_element_gives_none(self, printer):
        reply = b"@BDC PS\r\nII:03;BROKEN;\x0c"
        assert printer.cartridge_parser([reply]) is None
