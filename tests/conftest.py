"""Shared fixtures: a simulated printer that keeps its EEPROM in memory.

Every printer operation of ``EpsonPrinter`` goes through one method,
``fetch_oid_values(oid)``: the OID carries an EPSON-CTRL frame (two command
letters, a little-endian payload length, the payload). ``FakeEpsonPrinter``
replaces only that method, decodes the frame and answers like a real printer,
so the rest of the class runs unchanged and no network or USB is needed.
"""

import copy

import pytest

from epson_print_conf import EpsonPrinter

# Facts about the built-in printer database, taken before any EpsonPrinter
# instance exists: creating one expands aliases and "same-as" in place, which
# would hide the raw definitions the database tests check.
RAW_MODELS = set(EpsonPrinter.PRINTER_CONFIG)
RAW_ALIASES = {
    name: list(data["alias"])
    for name, data in EpsonPrinter.PRINTER_CONFIG.items()
    if "alias" in data
}
RAW_SAME_AS = {
    name: data["same-as"]
    for name, data in EpsonPrinter.PRINTER_CONFIG.items()
    if "same-as" in data
}

TEST_MODEL = "TEST-1"

#: A synthetic model shaped like the XP-205 family entries of the database.
TEST_CONFIG = {
    TEST_MODEL: {
        "read_key": [25, 7],
        "write_key": b"Maribaya",
        "main_waste": {"oids": [24, 25, 30], "divider": 73.5},
        "borderless_waste": {"oids": [26, 27, 34], "divider": 34.34},
        "raw_waste_reset": {
            24: 0, 25: 0, 30: 0, 28: 0, 29: 0, 46: 94,
            26: 0, 27: 0, 34: 0, 47: 94,
        },
        "serial_number": range(192, 202),
    }
}


class FakeEpsonPrinter(EpsonPrinter):
    """``EpsonPrinter`` answering EEPROM commands from an in-memory dict.

    ``device_read_key`` / ``device_write_key``: the keys the simulated printer
    accepts (default: the ones of the configured model).
    ``discard_writes``: answer ``:OK;`` to writes without storing them, as
    the XP-950 firmware described in ``write_eeprom`` does.
    ``wrong_address``: answer reads with the address off by one.
    """

    def __init__(self, *args, eeprom=None, device_read_key=None,
                 device_write_key=None, discard_writes=False,
                 wrong_address=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.eeprom = dict(eeprom or {})
        self.device_read_key = list(device_read_key or self.parm["read_key"])
        self.device_write_key = bytes(
            device_write_key or self.parm["write_key"])
        self.discard_writes = discard_writes
        self.wrong_address = wrong_address
        self.sent = []    # every decoded frame: (command, payload)
        self.writes = []  # every write the printer accepted: (address, value)

    def fetch_oid_values(self, oid, label="unknown"):
        if isinstance(oid, str):
            return [self._answer(oid)]
        return [
            self._answer(o) if isinstance(o, str) else (None, False)
            for o in oid
        ]

    def _answer(self, oid):
        prefix = self.EPSON_CTRL_TO_OID + "."
        if not oid.startswith(prefix):
            return (None, False)
        frame = bytes(int(x) for x in oid[len(prefix):].split("."))
        command = frame[:2].decode()
        length = int.from_bytes(frame[2:4], "little")
        payload = frame[4:]
        assert len(payload) == length, "frame length field is wrong"
        self.sent.append((command, payload))
        if command != "||":  # only EEPROM access is simulated
            return (None, False)
        op = payload[2]
        address = payload[5] | (payload[6] << 8)
        if list(payload[:2]) != self.device_read_key:
            return ("OctetString", b"||:%02X:NA;\x0c" % op)
        if op == ord("A"):
            reported = address + 1 if self.wrong_address else address
            value = self.eeprom.get(address, 0)
            return ("OctetString",
                    b"@BDC PS\r\nEE:%04X%02X;\x0c" % (reported, value))
        if op == ord("B"):
            value = payload[7]
            key = bytes(0 if b == 0 else b - 1 for b in payload[8:])
            if key != self.device_write_key:
                return ("OctetString", b"||:42:NA;\x0c")
            self.writes.append((address, value))
            if not self.discard_writes:
                self.eeprom[address] = value
            return ("OctetString", b"@BDC PS\r\n||:42:OK;\x0c")
        return ("OctetString", b"||:%02X:NA;\x0c" % op)


@pytest.fixture
def make_printer():
    """Build a ``FakeEpsonPrinter`` for TEST-1; keyword ``conf`` changes it."""
    def factory(conf=None, model=TEST_MODEL, **kwargs):
        config = copy.deepcopy(TEST_CONFIG)
        if conf:
            config[TEST_MODEL].update(copy.deepcopy(conf))
        return FakeEpsonPrinter(
            conf_dict=config, replace_conf=True, model=model, **kwargs)
    return factory
