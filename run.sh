#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

VENV="${VENV:-$ROOT/.venv}"

if [[ -n "${VIRTUAL_ENV:-}" ]] && [[ -x "${VIRTUAL_ENV}/bin/python" ]]; then
  :
elif [[ -x "$VENV/bin/python" ]]; then
  # shellcheck disable=SC1091
  source "$VENV/bin/activate"
else
  echo "未找到可用虚拟环境。" >&2
  echo "请先激活本项目的 venv，或创建：python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt" >&2
  exit 1
fi

if ! python -c "import uvicorn" 2>/dev/null; then
  echo "当前 Python 环境中未安装 uvicorn，请执行：pip install -r requirements.txt" >&2
  exit 1
fi

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

export PYTHONPATH="$ROOT"

exec python -m uvicorn src.main:app --host "${HOST:-0.0.0.0}" --port "${PORT:-8765}"
