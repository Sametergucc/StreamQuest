#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
.venv-linux/bin/python -m pip install --upgrade 'fastapi>=0.115.12,<1' 'starlette>=1.3.1,<2' 'pytest>=9.0.3,<10' 'PyNaCl>=1.6.2,<2'
.venv-linux/bin/python -m pip freeze > requirements.lock
echo "Updated direct dependency versions:"
.venv-linux/bin/python -c 'from importlib.metadata import version; print({name: version(name) for name in ("fastapi", "starlette", "pytest", "PyNaCl")})'
