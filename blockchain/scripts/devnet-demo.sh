#!/usr/bin/env bash
# Persistent local metadata DB + actual Devnet RPC. No mainnet or local-validator substitution.
set -euo pipefail
cd "$(dirname "$0")/.."
repo_root=$(cd .. && pwd)
api_root="$repo_root/apps/api"
base="$PWD/var/private-devnet"
[[ -f "$repo_root/docs/DEVNET_BOOTSTRAP.json" ]] || { echo "Deploy/bootstrap Devnet first; no demo transaction sent." >&2; exit 1; }
if [[ "${1:-}" == "--resume-expired-success" ]]; then
  [[ -f "$base/demo-journal.json" && -f "$repo_root/docs/DEVNET_DEMO_RECOVERY.json" ]] || { echo "Inspect the existing journal and prove expiry first." >&2; exit 1; }
elif [[ -n "${1:-}" || -e "$base/demo-journal.json" ]]; then
  echo "Existing demo journal or unsupported mode; refusing another funded run." >&2
  exit 1
fi
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
pg_bin=/usr/lib/postgresql/18/bin
pg_data="$HOME/.cache/streamquest/devnet-demo-pg"
if [[ ! -d "$pg_data" ]]; then
  mkdir -p "$(dirname "$pg_data")"
  "$pg_bin/initdb" -D "$pg_data" --no-locale --encoding=UTF8 --username=streamquest --auth-local=trust --auth-host=trust >/dev/null
fi
"$pg_bin/pg_ctl" -D "$pg_data" -l "$pg_data/server.log" -o "-p 55447 -h 127.0.0.1 -k $pg_data" start
trap '"$pg_bin/pg_ctl" -D "$pg_data" -m fast stop || true' EXIT
if ! "$pg_bin/psql" -h 127.0.0.1 -p 55447 -U streamquest -d postgres -At -c "SELECT datname FROM pg_database" | grep -qx streamquest_devnet_demo; then
  "$pg_bin/createdb" -h 127.0.0.1 -p 55447 -U streamquest streamquest_devnet_demo
fi
export STREAMQUEST_DATABASE_URL=postgresql+psycopg://streamquest@127.0.0.1:55447/streamquest_devnet_demo
export STREAMQUEST_SOLANA_CLUSTER=devnet
export STREAMQUEST_SOLANA_RPC_URL=https://api.devnet.solana.com
export STREAMQUEST_REWARD_MINT
STREAMQUEST_REWARD_MINT=$("$api_root/.venv-linux/bin/python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["reward_mint"])' "$repo_root/docs/DEVNET_BOOTSTRAP.json")
export STREAMQUEST_TESSERACT_BINARY=/mnt/c/Users/ERGUC/scoop/shims/tesseract.exe
export STREAMQUEST_TESSERACT_DATA_DIR=/mnt/c/Users/ERGUC/scoop/apps/tesseract-languages/4.1.0
export STREAMQUEST_FFMPEG_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffmpeg.exe
export STREAMQUEST_FFPROBE_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffprobe.exe
export STREAMQUEST_EVIDENCE_STORAGE_DIR="$api_root/var/private-evidence/devnet-demo"
mkdir -p "$STREAMQUEST_EVIDENCE_STORAGE_DIR"
(cd "$api_root" && .venv-linux/bin/alembic upgrade head)
node node_modules/typescript/bin/tsc --project tsconfig.json --outDir var/private-devnet/demo-build
node var/private-devnet/demo-build/scripts/devnet-demo.js "$@"
