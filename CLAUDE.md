# epson_print_conf (fork)

Fork of https://github.com/Ircama/epson_print_conf (remote `upstream`); the
fork is https://github.com/ddalsanto/epson_print_conf (remote `origin`).

## Upstream files

Files that also live upstream may be changed. Fork-only work in new files
(`tests/`, `pyproject.toml`, `CLAUDE.md`, `IDEAS.md`) keeps merges of
`upstream/main` simple, so prefer it when it costs nothing. So far the only
upstream file changed is `.gitignore` (the `!pyproject.toml` line, because
upstream ignores `*.toml`).

Bugs found in upstream code are recorded as `xfail(strict=True)` tests and
listed in `tests/README.md`; fixing them is an open item in `IDEAS.md`.

## Environment

uv, Python 3.12 (`.python-version`). Dependencies in `pyproject.toml` mirror
upstream's `requirements.txt`: when upstream changes `requirements.txt`, update
them with `uv add` / `uv remove`.

## Commands

- Tests: `uv run pytest`
- Lint: `uvx flake8 --max-line-length=100 tests` (upstream CI only runs
  `flake8 . --select=E9,F63,F7,F72,F82`, syntax errors and undefined names)
- Type check: none (the project has no type annotations to check against)
