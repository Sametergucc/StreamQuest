"""Read-only readiness and rent budget for the separate Devnet deployment."""

import hashlib
import json
import base64
from datetime import datetime, timezone
from pathlib import Path
import sys

import httpx
from solders.keypair import Keypair
from solders.pubkey import Pubkey

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "blockchain/var/private-devnet"
RPC = "https://api.devnet.solana.com"
GENESIS = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"


def rpc(method: str, params: list) -> object:
    response = httpx.post(
        RPC,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        timeout=30,
        trust_env=False,
    )
    response.raise_for_status()
    result = response.json()
    if "error" in result:
        raise RuntimeError("Devnet RPC request failed")
    return result["result"]


def main() -> None:
    if rpc("getGenesisHash", []) != GENESIS:
        raise SystemExit("Refusing a non-Devnet RPC")
    deployer = str(Keypair.from_json((BASE / "deployer-keypair.json").read_text()).pubkey())
    program = str(Keypair.from_json((BASE / "program-keypair.json").read_text()).pubkey())
    artifact = BASE / "artifacts/streamquest.so"
    size = artifact.stat().st_size
    # Exact --max-len avoids CLI's extra program-capacity allocation.
    required = (
        sum(
            int(rpc("getMinimumBalanceForRentExemption", [length]))
            for length in (size + 45, size + 37, 36)
        )
        + 500_000_000
    )
    balance = rpc("getBalance", [deployer, {"commitment": "finalized"}])["value"]
    account = rpc("getAccountInfo", [program, {"encoding": "base64", "commitment": "finalized"}])[
        "value"
    ]
    deployed = bool(
        account
        and account.get("executable")
        and account.get("owner") == "BPFLoaderUpgradeab1e11111111111111111111111"
    )
    deployment_signature = None
    receipt_path = BASE / "deployment-result.json"
    if deployed and receipt_path.exists() and receipt_path.stat().st_size:
        deployment_signature = json.loads(receipt_path.read_text()).get("signature")
    buffer_address = None
    buffer_account = None
    buffer_matches = False
    buffer_key_path = BASE / "deploy-buffer-keypair.json"
    if buffer_key_path.exists():
        buffer_address = str(Keypair.from_json(buffer_key_path.read_text()).pubkey())
        buffer_account = rpc(
            "getAccountInfo", [buffer_address, {"encoding": "base64", "commitment": "finalized"}]
        )["value"]
        if buffer_account:
            buffer_matches = (
                base64.b64decode(buffer_account["data"][0])[37:] == artifact.read_bytes()
            )
    deployed_hash = None
    if deployed:
        program_data_address = str(
            Pubkey.find_program_address(
                [bytes(Pubkey.from_string(program))],
                Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111"),
            )[0]
        )
        program_data = rpc(
            "getAccountInfo",
            [program_data_address, {"encoding": "base64", "commitment": "finalized"}],
        )["value"]
        if program_data:
            deployed_hash = hashlib.sha256(
                base64.b64decode(program_data["data"][0])[45:]
            ).hexdigest()
    reward_mint = None
    bootstrap_path = ROOT / "docs/DEVNET_BOOTSTRAP.json"
    if deployed and bootstrap_path.exists():
        bootstrap = json.loads(bootstrap_path.read_text())
        if bootstrap.get("cluster") != "devnet" or bootstrap.get("program_id") != program:
            raise SystemExit("Bootstrap metadata does not match this Devnet deployment")
        mint_address = bootstrap["reward_mint"]
        mint_account = rpc(
            "getAccountInfo", [mint_address, {"encoding": "jsonParsed", "commitment": "finalized"}]
        )["value"]
        if mint_account and mint_account["owner"] == "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA":
            parsed = mint_account["data"]["parsed"]
            if (
                parsed["type"] == "mint"
                and parsed["info"]["decimals"] == 6
                and parsed["info"]["isInitialized"]
            ):
                reward_mint = mint_address
    status = "funded_ready_for_deploy" if balance >= required else "awaiting_devnet_sol"
    if buffer_account:
        status = (
            "buffer_uploaded_ready_for_deploy" if buffer_matches else "buffer_upload_in_progress"
        )
    if deployed:
        status = "deployed_and_bootstrapped" if reward_mint else "deployed_pending_bootstrap"
    result = {
        "cluster": "devnet",
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "rpc": RPC,
        "genesis_hash": GENESIS,
        "deployer": deployer,
        "program_id": program,
        "artifact_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        "program_bytes": size,
        "balance_lamports": balance,
        "required_lamports": required,
        "status": status,
        "deployed": deployed,
        "deployment_signature": deployment_signature,
        "reward_mint": reward_mint,
        "deployed_artifact_sha256": deployed_hash,
        "artifact_matches_deployed": deployed_hash
        == hashlib.sha256(artifact.read_bytes()).hexdigest()
        if deployed_hash
        else False,
        "buffer_address": buffer_address,
        "buffer_lamports": buffer_account["lamports"] if buffer_account else 0,
        "buffer_fully_written": buffer_matches,
    }
    (ROOT / "docs/DEVNET_DEPLOYMENT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    if "--require-funded" in sys.argv and account is not None:
        raise SystemExit("Program address already exists; inspect before any deployment/upgrade")
    if "--require-funded" in sys.argv and balance < required:
        raise SystemExit("Deployment gated: insufficient valueless Devnet SOL")


if __name__ == "__main__":
    main()
