#!/usr/bin/env bash
# Persistent local development data, supervised services; never resets an existing ledger/DB.
set -euo pipefail
cd "$(dirname "$0")/.."
api_root=$PWD
repo_root=$(cd ../.. && pwd)
export PATH="$HOME/.cargo/bin:$HOME/.local/share/solana/install/active_release/bin:$PATH"
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
run_root="$HOME/.cache/streamquest/local-app"
mkdir -p "$run_root"
exec 9>"$run_root/services.lock"
flock -n 9 || { echo "The local backend supervisor is already running." >&2; exit 1; }
pg_bin=/usr/lib/postgresql/18/bin
pg_started=0
validator_pid=
api_pid=
worker_pid=
cleanup() {
  for task_pid in "$worker_pid" "$api_pid" "$validator_pid"; do
    if [[ -n "$task_pid" ]]; then kill "$task_pid" 2>/dev/null || true; wait "$task_pid" 2>/dev/null || true; fi
  done
  if [[ "$pg_started" == 1 ]]; then "$pg_bin/pg_ctl" -D "$run_root/pg" -m fast stop >/dev/null; fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
for port in 8899 8001 55448; do
  if ss -ltnH "sport = :$port" | grep -q .; then echo "Port $port is in use; refusing to replace its service." >&2; exit 1; fi
done
if [[ ! -d "$run_root/pg" ]]; then
  "$pg_bin/initdb" -D "$run_root/pg" --no-locale --encoding=UTF8 --username=streamquest --auth-local=trust --auth-host=trust >"$run_root/init.log"
fi
"$pg_bin/pg_ctl" -D "$run_root/pg" -l "$run_root/pg.log" -o "-p 55448 -h 127.0.0.1 -k $run_root" start
pg_started=1
if ! "$pg_bin/psql" -h 127.0.0.1 -p 55448 -U streamquest -d postgres -At -c 'SELECT datname FROM pg_database' | grep -qx streamquest_local_app; then
  "$pg_bin/createdb" -h 127.0.0.1 -p 55448 -U streamquest streamquest_local_app
fi
export ANCHOR_WALLET="$HOME/.config/solana/id.json"
export ANCHOR_PROVIDER_URL=http://127.0.0.1:8899
export STREAMQUEST_SOLANA_CLUSTER=localnet
export STREAMQUEST_SOLANA_RPC_URL="$ANCHOR_PROVIDER_URL"
authority=$(solana-keygen pubkey "$ANCHOR_WALLET")
solana-test-validator --ledger "$run_root/ledger" --bind-address 127.0.0.1 --rpc-port 8899 --faucet-port 9900 --gossip-port 19370 --dynamic-port-range 19400-19500 --limit-ledger-size 1000000 --ticks-per-slot 8 --upgradeable-program DVJ2q2uu2c6mDAsDnXhQC3NxJ6ixUxQPP4RbkbHgLg6r "$repo_root/blockchain/target/deploy/streamquest.so" "$authority" >"$run_root/validator.log" 2>&1 &
validator_pid=$!
for attempt in $(seq 1 120); do
  if solana --url "$ANCHOR_PROVIDER_URL" cluster-version >/dev/null 2>&1; then break; fi
  if ! kill -0 "$validator_pid" 2>/dev/null; then tail -25 "$run_root/validator.log"; exit 1; fi
  sleep 1
done
(cd "$repo_root/blockchain" && node node_modules/typescript/bin/tsc --outDir var/private-local/build && node var/private-local/build/scripts/bootstrap-local.js)
runtime="$repo_root/blockchain/var/private-local/runtime.json"
export STREAMQUEST_DATABASE_URL=postgresql+psycopg://streamquest@127.0.0.1:55448/streamquest_local_app
export STREAMQUEST_REWARD_MINT
STREAMQUEST_REWARD_MINT=$(.venv-linux/bin/python -c 'import json,sys; print(json.load(open(sys.argv[1]))["reward_mint"])' "$runtime")
export STREAMQUEST_PROGRAM_ID=DVJ2q2uu2c6mDAsDnXhQC3NxJ6ixUxQPP4RbkbHgLg6r
export STREAMQUEST_COORDINATOR_WALLET="$authority"
export STREAMQUEST_VERIFIER_WALLET="$authority"
export STREAMQUEST_AUTH_DOMAIN=localhost
export STREAMQUEST_WEB_ORIGIN=http://localhost:3000
export STREAMQUEST_COOKIE_SECURE=false
export STREAMQUEST_LOCAL_STREAMER_SIGNUP=true
export STREAMQUEST_EVIDENCE_STORAGE_DIR="$api_root/var/private-evidence/local-app"
export STREAMQUEST_TESSERACT_BINARY=/mnt/c/Users/ERGUC/scoop/shims/tesseract.exe
export STREAMQUEST_TESSERACT_DATA_DIR=/mnt/c/Users/ERGUC/scoop/apps/tesseract-languages/4.1.0
export STREAMQUEST_FFMPEG_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffmpeg.exe
export STREAMQUEST_FFPROBE_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffprobe.exe
.venv-linux/bin/alembic upgrade head
.venv-linux/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8001 >"$run_root/api.log" 2>&1 &
api_pid=$!
for attempt in $(seq 1 120); do
  if curl -fsS http://127.0.0.1:8001/ready >/dev/null 2>&1; then break; fi
  if ! kill -0 "$api_pid" 2>/dev/null; then tail -25 "$run_root/api.log"; exit 1; fi
  sleep 1
done
.venv-linux/bin/python scripts/bootstrap_local_app.py
.venv-linux/bin/python -m app.verification_worker >"$run_root/worker.log" 2>&1 &
worker_pid=$!
echo "Local backend ready: API http://localhost:8001, validator http://127.0.0.1:8899. Logs: $run_root"
while kill -0 "$api_pid" && kill -0 "$worker_pid" && kill -0 "$validator_pid"; do sleep 5; done
echo "A supervised service exited; inspect the local logs." >&2
exit 1
