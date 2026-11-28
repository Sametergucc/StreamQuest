"""Read actual Devnet deployment accounts/signatures without printing recovery secrets."""

import base64
import hashlib
import json
import sys

from solders.keypair import Keypair

from devnet_readiness import BASE, GENESIS, rpc


def main() -> None:
    if rpc("getGenesisHash", []) != GENESIS:
        raise SystemExit("Refusing a non-Devnet endpoint")
    accounts = []
    for name in ("deployer", "program", "deploy-buffer"):
        path = BASE / f"{name}-keypair.json"
        if not path.exists():
            continue
        address = str(Keypair.from_json(path.read_text()).pubkey())
        account = rpc(
            "getAccountInfo", [address, {"encoding": "base64", "commitment": "finalized"}]
        )["value"]
        signatures = rpc(
            "getSignaturesForAddress", [address, {"limit": 5, "commitment": "finalized"}]
        )
        details = {
            "name": name,
            "address": address,
            "exists": account is not None,
            "lamports": account["lamports"] if account else 0,
            "executable": bool(account and account["executable"]),
            "owner": account["owner"] if account else None,
            "data_bytes": len(base64.b64decode(account["data"][0])) if account else 0,
            "recent_signatures": [
                {"signature": item["signature"], "err": item["err"], "slot": item["slot"]}
                for item in signatures
            ],
        }
        if name == "deploy-buffer" and account:
            data = base64.b64decode(account["data"][0])
            artifact = (BASE / "artifacts/streamquest.so").read_bytes()
            details["buffer_sha256"] = hashlib.sha256(data[37:]).hexdigest()
            details["artifact_bytes_match"] = data[37:] == artifact
            authority = Keypair.from_json((BASE / "deployer-keypair.json").read_text()).pubkey()
            details["expected_buffer_authority"] = data[:5] == b"\x01\x00\x00\x00\x01" and data[
                5:37
            ] == bytes(authority)
            details["mismatched_900_byte_chunks"] = sum(
                data[37 + offset : 37 + offset + 900] != artifact[offset : offset + 900]
                for offset in range(0, len(artifact), 900)
            )
        accounts.append(details)
    print(json.dumps({"cluster": "devnet", "accounts": accounts}, indent=2))
    if "--require-complete-buffer" in sys.argv:
        program = next(item for item in accounts if item["name"] == "program")
        buffer = next((item for item in accounts if item["name"] == "deploy-buffer"), None)
        if (
            program["exists"]
            or not buffer
            or not buffer.get("artifact_bytes_match")
            or not buffer.get("expected_buffer_authority")
        ):
            raise SystemExit("Final deployment gated: inspect program/buffer bytes and authority")
        journal_path = BASE / "upload-journal.json"
        journal = json.loads(journal_path.read_text()) if journal_path.exists() else {}
        if journal.get("status") != "buffer_complete" or any(
            item["state"] in ("signed", "submitted") for item in journal.get("writes", [])
        ):
            raise SystemExit("Final deployment gated: known upload signatures remain unresolved")


if __name__ == "__main__":
    main()
