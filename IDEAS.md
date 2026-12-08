# Ideas and open questions

Proposals collected during the security review, the code review and the
first test suite (8.12.2026). None of them is started.

## Bugs found by the tests

- Fix `print_clean_nozzles`: it ignores its `power_clean` and `has_alt_mode`
  arguments, so the GUI's power clean runs as a normal clean.
- Fix the reinkpy TOML import: a `wkey` entry gives a `str` write key instead
  of `bytes`.
- Open question: fix them here (then remove the `xfail` markers), send them
  upstream as pull requests, or both?
- `get_waste_ink_levels` reads `main_waste`, `borderless_waste`,
  `first_waste`, `second_waste`, `third_waste`, while the XML import produces
  `third_waste` to `sixth_waste`: an imported fourth to sixth counter is never
  shown. Check whether this is a bug and add a test.

## Tests

- Move `test_wkey_gives_bytes_like_wkey1` from `test_parse_devices.py` to
  `test_known_issues.py`, so all known bugs are in one place.
- Replace the hand-built ST2 status and cartridge samples with real captures
  from our printer (they currently record behaviour, they do not prove it).
- Test the config-file replay mode (`read_config_file`, `mib_dict`).
- Add a GitHub Actions workflow on the fork that runs `uv run pytest`.
- GUI (`ui.py`) tests: out of scope so far; decide whether they are worth it.
- Lint: the sample XML in `test_parse_devices.py` has lines over 100
  characters; decide on a line-length setting for the tests.

## Code quality (upstream code)

- No tests upstream; the CI only checks syntax errors and undefined names.
- Very large classes: `EpsonPrinterUI` (4,600 lines, `__init__` 866 lines),
  `EpsonPrinter` (3,400 lines).
- The printer database is a 928-line dict inside `epson_print_conf.py`; it
  could live in a data file.
- The GUI runs printer requests on the Tk main thread: a slow printer freezes
  the window.
- About 90 broad `except Exception` / bare `except:` clauses, some ending in
  `pass`.
- Repeated code: the busy-cursor + `self.after(100, ...)` opening in about 15
  GUI methods; the log level saved and restored by hand in 10 places of
  `detect_access_key` (a context manager would fix both).
- Uneven style: type hints on about a quarter of the functions, `print()`
  mixed with `logging`.

## Security and packaging

- Docker: `start.sh` runs `git pull` at startup (the container runs whatever
  upstream holds then) and starts VNC with `-nopw`. Pin the code and set a
  VNC password if Docker is ever used.
- Pickle files run code when loaded: only load our own.
- `codeql-analysis.yml` uses `permissions: write-all`; reduce it, or disable
  the upstream workflows on the fork.
- Nix: `dependencies.nix` pins `epson_usb` 0.1.0 while `requirements.txt`
  needs >= 0.1.2, and the `tk_date_entry` hash is in hex rather than the SRI
  format Nix expects.
- Unreviewed dependencies: `epson-usb`, `tk-date-entry`, `text-console`,
  `pysnmp_sync_adapter`, `pyprintlpr`, `epson_escp2` (small packages,
  apparently by the same author). `tk-date-entry` is built from source on
  install.
