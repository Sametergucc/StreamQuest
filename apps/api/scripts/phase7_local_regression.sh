#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export STREAMQUEST_PHASE6_REPORT="$(cd ../../.. && pwd)/docs/PHASE7_LOCAL_RESULTS.json"
bash phase6_integration.sh
