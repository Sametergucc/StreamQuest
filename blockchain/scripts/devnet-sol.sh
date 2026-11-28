#!/usr/bin/env bash
# Run only the separately approved wrapped SOL Devnet deployment's local services.
set -euo pipefail
cd "$(dirname "$0")/.."
repo_root=$(cd .. && pwd)
api_root="$repo_root/apps/api"
base="$PWD/var/private-devnet-sol"
report="$repo_root/docs/DEVNET_SOL_BOOTSTRAP.json"
results="$repo_root/docs/DEVNET_SOL_DEMO_RESULTS.json"
mode="${1:-}"
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
[[ -f "$report" && -d "$base" ]] || { echo "SOL Devnet bootstrap is required." >&2; exit 1; }
case "$mode" in
  demo)
    [[ ! -e "$base/demo-journal.json" && ! -e "$results" ]] || {
      echo "Inspect the existing SOL demo journal before sending any replacement." >&2
      exit 1
    }
    ;;
  api) ;;
  *) echo "Use demo or api." >&2; exit 1 ;;
esac
umask 077
exec 9>"$base/runtime.lock"
flock -n 9 || { echo "A SOL Devnet runtime is already running." >&2; exit 1; }
for port in 55449 18078; do
  if ss -ltnH "sport = :$port" | grep -q .; then
    echo "Port $port is occupied. Preserve the existing service." >&2
    exit 1
  fi
done

export PATH="$HOME/.cargo/bin:$HOME/.local/share/solana/install/active_release/bin:$PATH"
export STREAMQUEST_DEVNET_SOL_DEMO=1
export STREAMQUEST_DATABASE_URL=postgresql+psycopg://streamquest@127.0.0.1:55449/streamquest_devnet_sol
export STREAMQUEST_SOLANA_CLUSTER=devnet
export STREAMQUEST_SOLANA_RPC_URL=https://api.devnet.solana.com
export STREAMQUEST_WEB_ORIGIN=http://localhost:3001
export STREAMQUEST_AUTH_DOMAIN=localhost
export STREAMQUEST_COOKIE_SECURE=false
export STREAMQUEST_LOCAL_STREAMER_SIGNUP=false
export STREAMQUEST_REWARD_MINT=So11111111111111111111111111111111111111112
export STREAMQUEST_TESSERACT_BINARY=/mnt/c/Users/ERGUC/scoop/shims/tesseract.exe
export STREAMQUEST_TESSERACT_DATA_DIR=/mnt/c/Users/ERGUC/scoop/apps/tesseract-languages/4.1.0
export STREAMQUEST_FFMPEG_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffmpeg.exe
export STREAMQUEST_FFPROBE_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffprobe.exe
export STREAMQUEST_EVIDENCE_STORAGE_DIR="$api_root/var/private-evidence/devnet-sol"

# Browser sessions use a different cookie name even though they share a loopback hostname.
export STREAMQUEST_SESSION_COOKIE=sq_devnet_sol_session
mapfile -t identities < <(python3 - "$report" <<'PY'
import json, sys
with open(sys.argv[1]) as handle:
    data = json.load(handle)
assert data["cluster"] == "devnet"
assert data["reward_mint"] == "So11111111111111111111111111111111111111112"
for key in ("program_id", "verifier", "coordinator"):
    print(data[key])
PY
)
[[ ${#identities[@]} == 3 ]]
export STREAMQUEST_PROGRAM_ID="${identities[0]}"
export STREAMQUEST_VERIFIER_WALLET="${identities[1]}"
export STREAMQUEST_COORDINATOR_WALLET="${identities[2]}"
[[ "$STREAMQUEST_PROGRAM_ID" != GMQUTTZRxaHwJpcd252iHx3P9eeuXRntP8c2p8vrcNs1 ]]

pg_bin=/usr/lib/postgresql/18/bin
pg_data="$HOME/.cache/streamquest/devnet-sol-pg"
if [[ ! -f "$pg_data/PG_VERSION" ]]; then
  mkdir -p "$(dirname "$pg_data")"
  "$pg_bin/initdb" -D "$pg_data" --no-locale --encoding=UTF8 --username=streamquest --auth-local=trust --auth-host=trust >"$base/postgres-init.log"
fi
"$pg_bin/pg_ctl" -D "$pg_data" -l "$pg_data/server.log" -o "-p 55449 -h 127.0.0.1 -k $pg_data" start
api_pid=
worker_pid=
cleanup() {
  for pid in "$worker_pid" "$api_pid"; do
    if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
  done
  "$pg_bin/pg_ctl" -D "$pg_data" -m fast stop
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
if ! "$pg_bin/psql" -h 127.0.0.1 -p 55449 -U streamquest -d postgres -At -c 'SELECT datname FROM pg_database' | grep -qx streamquest_devnet_sol; then
  "$pg_bin/createdb" -h 127.0.0.1 -p 55449 -U streamquest streamquest_devnet_sol
fi
mkdir -p "$STREAMQUEST_EVIDENCE_STORAGE_DIR"
(cd "$api_root" && .venv-linux/bin/alembic upgrade head)
if [[ "$mode" == demo ]]; then
  node node_modules/typescript/bin/tsc --project tsconfig.json --outDir "$base/demo-build"
  node "$base/demo-build/scripts/devnet-demo.js"
else
  cd "$api_root"
  .venv-linux/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 18078 --ws wsproto &
  api_pid=$!
  .venv-linux/bin/python -m app.verification_worker &
  worker_pid=$!
  wait -n "$api_pid" "$worker_pid"
fi
