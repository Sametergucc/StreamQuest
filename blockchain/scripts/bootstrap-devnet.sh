#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc --project tsconfig.json --outDir var/private-devnet/bootstrap
node var/private-devnet/bootstrap/scripts/bootstrap-devnet.js
