#!/usr/bin/env bash
# Run acceptance only against a newly created disposable PostgreSQL cluster.
set -euo pipefail
cd "$(dirname "$0")/.."
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
task_pg=$(mktemp -d /tmp/streamquest-phase5-final-pg-XXXXXX)
pg_bin=/usr/lib/postgresql/18/bin
"$pg_bin/initdb" -D "$task_pg/data" --no-locale --encoding=UTF8 --username=streamquest --auth-local=trust --auth-host=trust > "$task_pg/init.log"
trap '"$pg_bin/pg_ctl" -D "$task_pg/data" -m fast stop || true' EXIT
"$pg_bin/pg_ctl" -D "$task_pg/data" -l "$task_pg/server.log" -o "-p 55439 -h 127.0.0.1 -k $task_pg" start
"$pg_bin/createdb" -h 127.0.0.1 -p 55439 -U streamquest streamquest_test
export STREAMQUEST_DATABASE_URL=postgresql+psycopg://streamquest@127.0.0.1:55439/streamquest_test
export STREAMQUEST_REWARD_MINT=So11111111111111111111111111111111111111112
export STREAMQUEST_TESSERACT_BINARY=/mnt/c/Users/ERGUC/scoop/shims/tesseract.exe
export STREAMQUEST_FFMPEG_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffmpeg.exe
export STREAMQUEST_FFPROBE_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffprobe.exe
export STREAMQUEST_TESSERACT_DATA_DIR=/mnt/c/Users/ERGUC/scoop/apps/tesseract-languages/4.1.0
export STREAMQUEST_EVIDENCE_STORAGE_DIR="$PWD/var/private-evidence/phase5-acceptance"
mkdir -p "$STREAMQUEST_EVIDENCE_STORAGE_DIR"
task_test_tmp=$(mktemp -d "$STREAMQUEST_EVIDENCE_STORAGE_DIR/pytest-XXXXXX")
echo "Disposable PostgreSQL: $task_pg"
.venv-linux/bin/alembic upgrade head
.venv-linux/bin/alembic downgrade base
.venv-linux/bin/alembic upgrade head
.venv-linux/bin/python -m pytest -q --basetemp="$task_test_tmp"
.venv-linux/bin/ruff check app migrations tests scripts/phase5_real_gta_fixture_acceptance.py
.venv-linux/bin/ruff format --check app migrations tests scripts/phase5_real_gta_fixture_acceptance.py
