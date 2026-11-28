#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/share/solana/install/active_release/bin:$PATH"
cd "$(dirname "$0")/.."
api_root=$(cd ../apps/api && pwd)
"$api_root/.venv-linux/bin/python" "$api_root/scripts/devnet_readiness.py" --require-funded
base="$PWD/var/private-devnet"
program_id=$(solana-keygen pubkey "$base/program-keypair.json")
# Stop instead of silently upgrading an existing public deployment.
if solana --url https://api.devnet.solana.com account "$program_id" >/dev/null 2>&1; then
  echo "Program address already exists; inspect it before any upgrade." >&2
  exit 1
fi
bytes=$(wc -c < "$base/artifacts/streamquest.so")
if [[ -e "$base/deploy-buffer-keypair.json" ]]; then
  echo "A deployment buffer key already exists; inspect its account/signatures before resuming." >&2
  exit 1
fi
solana-keygen new --silent --no-bip39-passphrase --outfile "$base/deploy-buffer-keypair.json" >/dev/null
# Keep any CLI recovery material private, including failure diagnostics.
if ! solana --url https://api.devnet.solana.com --keypair "$base/deployer-keypair.json" program deploy "$base/artifacts/streamquest.so" --program-id "$base/program-keypair.json" --buffer "$base/deploy-buffer-keypair.json" --upgrade-authority "$base/deployer-keypair.json" --max-len "$bytes" --use-rpc --output json > "$base/deployment-result.json" 2> "$base/deployment-stderr.log"; then
  echo "Deployment did not finish cleanly. Inspect the saved buffer/account state and private diagnostics; do not blindly retry." >&2
  exit 1
fi
solana --url https://api.devnet.solana.com program show "$program_id" --output json
"$api_root/.venv-linux/bin/python" "$api_root/scripts/devnet_readiness.py"
