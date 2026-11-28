#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
api_root=$PWD
repo_root=$(cd ../.. && pwd)
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
export PATH="$HOME/.cargo/bin:$HOME/.local/share/solana/install/active_release/bin:$PATH"
task_run=$(mktemp -d /tmp/streamquest-phase6-XXXXXX)
pg_bin=/usr/lib/postgresql/18/bin
validator_pid=
cleanup() {
  if [[ -n "$validator_pid" ]]; then kill "$validator_pid" 2>/dev/null || true; wait "$validator_pid" 2>/dev/null || true; fi
  "$pg_bin/pg_ctl" -D "$task_run/pg" -m fast stop || true
}
trap cleanup EXIT
"$pg_bin/initdb" -D "$task_run/pg" --no-locale --encoding=UTF8 --username=streamquest --auth-local=trust --auth-host=trust > "$task_run/init.log"
"$pg_bin/pg_ctl" -D "$task_run/pg" -l "$task_run/pg.log" -o "-p 55446 -h 127.0.0.1 -k $task_run" start
"$pg_bin/createdb" -h 127.0.0.1 -p 55446 -U streamquest streamquest_test
export STREAMQUEST_DATABASE_URL=postgresql+psycopg://streamquest@127.0.0.1:55446/streamquest_test
export STREAMQUEST_REWARD_MINT=So11111111111111111111111111111111111111112
export STREAMQUEST_SOLANA_RPC_URL=http://127.0.0.1:18899
export STREAMQUEST_SOLANA_CLUSTER=localnet
export STREAMQUEST_TESSERACT_BINARY=/mnt/c/Users/ERGUC/scoop/shims/tesseract.exe
export STREAMQUEST_FFMPEG_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffmpeg.exe
export STREAMQUEST_FFPROBE_BINARY=/mnt/c/Users/ERGUC/scoop/shims/ffprobe.exe
export STREAMQUEST_TESSERACT_DATA_DIR=/mnt/c/Users/ERGUC/scoop/apps/tesseract-languages/4.1.0
export STREAMQUEST_EVIDENCE_STORAGE_DIR="$api_root/var/private-evidence/phase6-${task_run##*/}"
export STREAMQUEST_PHASE6=1
export STREAMQUEST_PHASE6_REPORT="${STREAMQUEST_PHASE6_REPORT:-$repo_root/docs/PHASE6_RESULTS.json}"
export STREAMQUEST_PHASE6_RUN_DIR="$task_run"
export ANCHOR_PROVIDER_URL=http://127.0.0.1:18899
export ANCHOR_WALLET="$HOME/.config/solana/id.json"
mkdir -p "$STREAMQUEST_EVIDENCE_STORAGE_DIR"
.venv-linux/bin/alembic upgrade head
authority=$(solana-keygen pubkey "$ANCHOR_WALLET")
solana-test-validator --ledger "$task_run/ledger" --bind-address 127.0.0.1 --rpc-port 18899 --faucet-port 19900 --gossip-port 19101 --dynamic-port-range 19000-19100 --limit-ledger-size 1000000 --ticks-per-slot 8 --upgradeable-program DVJ2q2uu2c6mDAsDnXhQC3NxJ6ixUxQPP4RbkbHgLg6r "$repo_root/blockchain/target/deploy/streamquest.so" "$authority" > "$task_run/validator.log" 2>&1 &
validator_pid=$!
echo "Phase 6 isolated run: $task_run"
for attempt in $(seq 1 120); do
  if solana --url "$ANCHOR_PROVIDER_URL" cluster-version >/dev/null 2>&1; then break; fi
  if ! kill -0 "$validator_pid" 2>/dev/null; then tail -40 "$task_run/validator.log"; exit 1; fi
  sleep 1
done
cd "$repo_root/blockchain"
node node_modules/ts-mocha/bin/ts-mocha -p tsconfig.json -t 1000000 tests/phase6.ts
