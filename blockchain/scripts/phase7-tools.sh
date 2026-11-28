#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.cargo/bin:$HOME/.local/share/solana/install/active_release/bin:$PATH"
case "${1:-}" in
  pow-install) timeout 240 cargo install devnet-pow --locked ;;
  pow-install-current) CARGO_TARGET_DIR=/tmp/streamquest-phase7-pow-target timeout 240 cargo install devnet-pow ;;
  pow-install-legacy)
    rustup toolchain install 1.70.0 --profile minimal --no-self-update
    CARGO_TARGET_DIR="$HOME/.cache/streamquest/pow-legacy" timeout 300 cargo +1.70.0 install devnet-pow --locked
    ;;
  pow-list) devnet-pow -u https://api.devnet.solana.com get-all-faucets ;;
  pow-help) devnet-pow mine --help ;;
  rust-audit) cargo audit --file "$(dirname "$0")/../Cargo.lock" ;;
  audit-install) timeout 240 cargo install cargo-audit --locked ;;
  *) echo "Unknown Phase 7 tool action" >&2; exit 2 ;;
esac
