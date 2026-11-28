#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.cargo/bin:$HOME/.local/share/solana/install/active_release/bin:$PATH"
cd "$(dirname "$0")/.."
case "${1:-}" in
  rust-audit) cargo audit --json > ../apps/api/var/private-evidence/phase7-rust-audit.json ;;
  anchor-test)
    unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
    cargo fmt --all -- --check
    node node_modules/typescript/bin/tsc --noEmit
    node node_modules/prettier/bin-prettier.js 'tests/**/*.ts' --check
    anchor test --skip-build --validator legacy
    ;;
  python-audit)
    audit_env="$HOME/.cache/streamquest/phase7-audit"
    if [[ ! -x "$audit_env/bin/pip-audit" ]]; then
      python3 -m venv "$audit_env"
      "$audit_env/bin/python" -m pip install pip-audit >/dev/null
    fi
    "$audit_env/bin/pip-audit" --disable-pip --no-deps -r ../apps/api/requirements.lock -f json -o ../apps/api/var/private-evidence/phase7-python-audit-final.json
    ;;
  *) exit 2 ;;
esac
