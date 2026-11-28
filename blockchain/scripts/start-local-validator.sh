#!/usr/bin/env bash
set -euo pipefail
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy

# Localnet only. The ledger remains between runs unless deliberately removed.
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec solana-test-validator --ledger "$script_dir/../.local-ledger" --bind-address 127.0.0.1
