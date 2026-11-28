#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.cargo/bin:$HOME/.local/share/solana/install/active_release/bin:$PATH"
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
cd "$(dirname "$0")/.."
task_run=$(mktemp -d /tmp/streamquest-phase7-contract-XXXXXX)
export ANCHOR_PROVIDER_URL=http://127.0.0.1:18999
export ANCHOR_WALLET="$HOME/.config/solana/id.json"
authority=$(solana-keygen pubkey "$ANCHOR_WALLET")
solana-test-validator --ledger "$task_run/ledger" --bind-address 127.0.0.1 --rpc-port 18999 --gossip-port 19350 --faucet-port 19800 --dynamic-port-range 19200-19300 --ticks-per-slot 8 --limit-ledger-size 1000000 --upgradeable-program DVJ2q2uu2c6mDAsDnXhQC3NxJ6ixUxQPP4RbkbHgLg6r "$PWD/target/deploy/streamquest.so" "$authority" > "$task_run/validator.log" 2>&1 &
validator_pid=$!
trap 'kill "$validator_pid" 2>/dev/null || true; wait "$validator_pid" 2>/dev/null || true' EXIT
echo "Phase 7 contract ledger: $task_run"
for attempt in $(seq 1 120); do
  if solana --url "$ANCHOR_PROVIDER_URL" cluster-version >/dev/null 2>&1; then break; fi
  if ! kill -0 "$validator_pid" 2>/dev/null; then tail -30 "$task_run/validator.log"; exit 1; fi
  sleep 1
done
node node_modules/ts-mocha/bin/ts-mocha -p tsconfig.json -t 1000000 tests/streamquest.ts
