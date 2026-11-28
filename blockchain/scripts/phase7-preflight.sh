#!/usr/bin/env bash
# Read-only network/wallet inventory. Never prints keypair contents or changes CLI defaults.
set -euo pipefail
export PATH="$HOME/.cargo/bin:$HOME/.local/share/solana/install/active_release/bin:$PATH"
cd "$(dirname "$0")/.."
echo "TOOLCHAIN"
solana --version
anchor --version
echo "ARTIFACT"
sha256sum target/deploy/streamquest.so
wc -c < target/deploy/streamquest.so
echo "LOCAL WALLET PUBLIC ADDRESS"
solana-keygen pubkey "$HOME/.config/solana/id.json"
echo "DEVNET CONNECTIVITY"
timeout 25 solana --url https://api.devnet.solana.com --rpc-timeout 15 genesis-hash
echo "EXISTING WALLET DEVNET BALANCE"
timeout 25 solana --url https://api.devnet.solana.com --rpc-timeout 15 balance --keypair "$HOME/.config/solana/id.json" --lamports
echo "RENT FOR PROGRAM DATA"
program_bytes=$(wc -c < target/deploy/streamquest.so)
timeout 25 solana --url https://api.devnet.solana.com --rpc-timeout 15 rent "$((program_bytes + 45))" --lamports
