#!/usr/bin/env bash
set -euo pipefail
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy

if [[ "$#" -ne 3 ]]; then
  echo "Usage: $0 <local-mint-address> <recipient-token-account> <amount-in-SQUSD>" >&2
  exit 2
fi

mint="$1"
recipient_token_account="$2"
amount="$3"
if [[ ! "$amount" =~ ^[0-9]+(\.[0-9]{1,6})?$ ]]; then
  echo "Amount must be a nonnegative decimal with at most six fractional digits." >&2
  exit 2
fi
rpc="http://127.0.0.1:8899"
solana --url "$rpc" cluster-version >/dev/null
echo "Minting valueless SQUSD on localnet only."
spl-token --url "$rpc" mint "$mint" "$amount" "$recipient_token_account"
