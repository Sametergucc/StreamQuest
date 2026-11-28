#!/usr/bin/env bash
# Build a separate Devnet ID without altering localnet source, keys or CLI defaults.
set -euo pipefail
export PATH="$HOME/.cargo/bin:$HOME/.local/share/solana/install/active_release/bin:$PATH"
cd "$(dirname "$0")/.."
umask 077
base="$PWD/var/private-devnet"
mkdir -p "$base/artifacts"
bash scripts/prepare-devnet-wallet.sh
program_key="$base/program-keypair.json"
if [[ ! -f "$program_key" ]]; then
  solana-keygen new --silent --no-bip39-passphrase --outfile "$program_key" >/dev/null
fi
program_id=$(solana-keygen pubkey "$program_key")
task_build=$(mktemp -d /tmp/streamquest-devnet-build-XXXXXX)
cp Cargo.toml Cargo.lock rust-toolchain.toml "$task_build/"
cp -a programs "$task_build/"
python3 - "$task_build/programs/streamquest/src/lib.rs" "$program_id" <<'PY'
import pathlib, sys
p=pathlib.Path(sys.argv[1])
p.write_text(p.read_text().replace('DVJ2q2uu2c6mDAsDnXhQC3NxJ6ixUxQPP4RbkbHgLg6r', sys.argv[2]))
PY
export CARGO_TARGET_DIR="$PWD/target"
cargo build-sbf --manifest-path "$task_build/programs/streamquest/Cargo.toml" --tools-version v1.57 --sbf-out-dir "$base/artifacts"
echo "Devnet artifact program ID: $program_id"
sha256sum "$base/artifacts/streamquest.so"
