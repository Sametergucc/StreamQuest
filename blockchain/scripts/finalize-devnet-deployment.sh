#!/usr/bin/env bash
# One final deploy from the byte-verified original buffer. No parallel upload or automatic retry.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/share/solana/install/active_release/bin:$PATH"
base="$PWD/var/private-devnet"
api_root=$(cd ../apps/api && pwd)
[[ ! -e "$base/final-deploy-attempt.json" ]] || { echo "A final deployment was already attempted; inspect chain/signatures before recovery." >&2; exit 1; }
"$api_root/.venv-linux/bin/python" "$api_root/scripts/inspect_devnet_deployment.py" --require-complete-buffer
"$api_root/.venv-linux/bin/python" -c 'import json,sys; from datetime import datetime,timezone; from pathlib import Path; path=Path(sys.argv[1]); path.write_text(json.dumps({"cluster":"devnet","status":"attempting_final_deployment","started_at":datetime.now(timezone.utc).isoformat()},indent=2))' "$base/final-deploy-attempt.json"
if ! solana --url https://api.devnet.solana.com --keypair "$base/deployer-keypair.json" program deploy --buffer "$base/deploy-buffer-keypair.json" --program-id "$base/program-keypair.json" --upgrade-authority "$base/deployer-keypair.json" --max-len 391312 --max-sign-attempts 1 --use-rpc --output json >"$base/deployment-result.json" 2>"$base/final-deploy-stderr.log"; then
  echo "Final deployment did not return success. Preserve the attempt marker and inspect chain state/private diagnostics." >&2
  exit 1
fi
"$api_root/.venv-linux/bin/python" "$api_root/scripts/devnet_readiness.py"
"$api_root/.venv-linux/bin/python" -c 'import json,sys; from pathlib import Path; proof=json.loads(Path(sys.argv[1]).read_text()); assert proof["deployed"] and proof["artifact_matches_deployed"], "Inspect deployment before marking the attempt successful"; path=Path(sys.argv[2]); result=json.loads(path.read_text()); result.update(status="finalized_deployed",signature=proof["deployment_signature"]); path.write_text(json.dumps(result,indent=2))' "$api_root/../../docs/DEVNET_DEPLOYMENT.json" "$base/final-deploy-attempt.json"
