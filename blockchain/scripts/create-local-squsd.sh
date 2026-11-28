#!/usr/bin/env bash
set -euo pipefail
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy

rpc="http://127.0.0.1:8899"
solana --url "$rpc" cluster-version >/dev/null
echo "Creating a six-decimal valueless SQUSD development mint on localnet only."
spl-token --url "$rpc" create-token --decimals 6
echo "Record the mint address above. Create recipient accounts and mint only for local development."
