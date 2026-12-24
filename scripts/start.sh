#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"

command -v uv >/dev/null 2>&1 || { echo "Install uv first." >&2; exit 1; }
command -v node >/dev/null 2>&1 || { echo "Install Node.js 22.12+ first." >&2; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "Install npm first." >&2; exit 1; }

uv sync --locked
npm --prefix frontend ci --ignore-scripts --no-fund --no-audit
npm --prefix frontend run build
exec uv run --locked uvicorn app.main:app --host 127.0.0.1 --port "${PORT:-8000}"
