#!/usr/bin/env bash
# Create a separate Devnet payer without changing Solana defaults or printing secrets.
set -euo pipefail
export PATH="$HOME/.local/share/solana/install/active_release/bin:$PATH"
cd "$(dirname "$0")/.."
umask 077
mkdir -p var/private-devnet
wallet="$PWD/var/private-devnet/deployer-keypair.json"
if [[ ! -e "$wallet" ]]; then
  solana-keygen new --silent --no-bip39-passphrase --outfile "$wallet" >/dev/null
fi
solana-keygen pubkey "$wallet"
