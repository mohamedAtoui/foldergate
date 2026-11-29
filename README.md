# FolderGate

Inspect repository-controlled IDE configuration before opening a project.
FolderGate finds hidden rule text, local MCP launchers, lifecycle commands, and
executable indicators. It can create a copy with its supported triggers removed.

This is a defensive prototype. A clean scan is not a guarantee that a repository
is safe, and an automatic command is not necessarily malicious.

## Quick start

Python 3.11 or 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --frozen
uv run foldergate scan fixtures/demo-trapped
uv run foldergate triggers fixtures/demo-trapped
uv run pytest
```

Scanning and trigger extraction are static: neither runs repository commands.

## Web interface

```bash
uv run uvicorn foldergate.api:app --reload
```

In another terminal:

```bash
cd web
npm ci
npm run dev
```

The development UI runs on port 5173 and proxies `/api` to port 8000. Build it
with `npm run build` to serve the built interface from the API process.

## Detection and evaluation

The scanner covers selected Cursor/Claude rule files, MCP configuration,
VS Code folder-open tasks, Claude lifecycle hooks, Dev Container lifecycle
commands, and planted executable indicators. See the
[coverage and output contract](docs/coverage.md) for exact paths and limitations.

```bash
uv run python -m foldergate.evaluate fixtures/evaluation.json
```

The committed [synthetic corpus](fixtures/evaluation.json) contains 9 hostile
fixtures and 6 benign examples. Current results: 9 true positives, 0 false
negatives, 1 false positive, and 5 true negatives. The benign executable build
script is deliberately retained as a known false positive. This small,
self-authored corpus does not estimate performance on real-world repositories.

## Optional emulation

`uv run foldergate emulate fixtures/demo-trapped --offline` replays a recorded
trace; it is not a fresh execution. Live emulation requires Modal configuration
and `uv sync --group modal`. It runs extracted commands in a sandbox with egress
denied. It does not launch a real IDE or establish that every editor would run
those commands automatically.

## Structure

- `foldergate/` — scanner, configuration parser, defanger, CLI, and API.
- `web/` — interface.
- `fixtures/` — self-authored, harmless test payloads and labelled corpus.
- `tests/` — parsing, detection, API, neutralisation, and source-preservation checks.

Use uv for dependencies and Ruff for Python formatting. Hostile fixtures are
excluded from linting and must never be executed outside the documented sandbox.
