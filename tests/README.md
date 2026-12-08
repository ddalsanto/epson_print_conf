# Tests

Automated tests for the fork of
[Ircama/epson_print_conf](https://github.com/Ircama/epson_print_conf).
They need no printer: the network and USB are replaced by a simulated printer.

The tests live only in this folder (plus `pyproject.toml`), so merging new
upstream commits never conflicts with them. When upstream changes behaviour,
some tests may fail after a merge: check whether the change is intended and
update the test, or report the bug upstream.

## How to run

From the repository root (uv installs pytest from the `dev` group of
`pyproject.toml` on the first run):

```bash
uv run pytest
```

Useful options:

```bash
uv run pytest -v                  # one line per test
uv run pytest tests/test_eeprom.py
uv run pytest -k waste            # only tests whose name contains "waste"
uv run pytest --runxfail          # show the real failure of the known bugs
```

## What is covered

| File | What it checks |
|---|---|
| `conftest.py` | `FakeEpsonPrinter`: replaces `EpsonPrinter.fetch_oid_values` (the one method every printer operation goes through), decodes the EPSON-CTRL frame and answers EEPROM reads and writes from an in-memory dict. Options simulate a wrong read or write key, a printer that answers `:OK;` without storing the value, and a reply for the wrong address. |
| `test_encoding.py` | Write key encoding (`caesar`), EPSON-CTRL OID frames, EEPROM read/write frames, model name parsing (`get_printer_models`), alias and `same-as` expansion. |
| `test_eeprom.py` | EEPROM read and write with read-back verification, dry-run (never writes), waste ink levels, waste reset (raw cells, counter zeroing, completion masks, refusals). |
| `test_status_parsers.py` | ST2 status replies and cartridge replies. The samples are built from the format the parsers implement, not captured from a printer: they record today's behaviour. |
| `test_parse_devices.py` | Import of `devices.xml` and reinkpy TOML databases, the strict parser of waste reset close steps, `normalize_config`. |
| `test_printer_config.py` | Consistency of every model in the built-in database: key and address ranges, waste counters, serial number ranges, aliases and `same-as` targets. |
| `test_known_issues.py` | Upstream bugs recorded as strict expected failures (see below). |

The GUI (`ui.py`) is not tested.

## Known upstream bugs

Marked `xfail(strict=True)`: they are reported as `x` and do not fail the
run. When upstream fixes one, its test passes, pytest reports it as a failure
(`XPASS(strict)`), and the marker can be removed.

- `print_clean_nozzles` ignores its `power_clean` and `has_alt_mode`
  arguments, so the GUI's power-clean choice is lost
  (`test_known_issues.py`).
- A reinkpy TOML entry with `wkey` produces a `str` write key instead of
  `bytes`, which the write path cannot encode
  (`test_parse_devices.py::TestGenerateConfigFromToml::test_wkey_gives_bytes_like_wkey1`).
