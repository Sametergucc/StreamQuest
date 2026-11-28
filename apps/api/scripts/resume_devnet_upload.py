"""Pace writes to the existing reviewed Devnet buffer; journal before each submission."""

import base64
import hashlib
import json
import os
import struct
import time
from datetime import datetime, timezone

import httpx
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.transaction import Transaction

from devnet_readiness import BASE, GENESIS, RPC

LOADER = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")
ARTIFACT_HASH = "ece35255c2b384cec0d19c58f41dac82de98d2b521b423c7a7331b783c3c48dc"
JOURNAL = BASE / "upload-journal.json"


class PacedRpc:
    def __init__(self) -> None:
        self.client = httpx.Client(timeout=30, trust_env=False)
        self.previous_request = 0.0

    def call(self, method: str, params: list) -> object:
        # Stay below the documented per-method public quota. Never rotate endpoints.
        time.sleep(max(0, 0.7 - (time.monotonic() - self.previous_request)))
        self.previous_request = time.monotonic()
        response = self.client.post(
            RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        )
        if response.status_code == 429:
            raise RuntimeError(
                f"RPC rate limit; stop and honor Retry-After={response.headers.get('retry-after', 'unspecified')}. Inspect journal before resuming."
            )
        response.raise_for_status()
        result = response.json()
        if "error" in result:
            raise RuntimeError(
                f"{method} rejected: {result['error'].get('code')}; inspect the saved signature"
            )
        return result["result"]

    def account(self, address: Pubkey, min_slot: int = 0) -> dict | None:
        return self.call(
            "getAccountInfo",
            [
                str(address),
                {"encoding": "base64", "commitment": "finalized", "minContextSlot": min_slot},
            ],
        )["value"]


def save(journal: dict) -> None:
    temporary = JOURNAL.with_suffix(".tmp")
    with temporary.open("w") as handle:
        json.dump(journal, handle, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, JOURNAL)


def reconcile(rpc: PacedRpc, journal: dict, *, wait: bool) -> None:
    deadline = time.monotonic() + (180 if wait else 0)
    while True:
        unresolved = [
            item for item in journal["writes"] if item["state"] in ("signed", "submitted")
        ]
        if not unresolved:
            return
        height = rpc.call("getBlockHeight", [{"commitment": "confirmed"}])
        for start in range(0, len(unresolved), 100):
            batch = unresolved[start : start + 100]
            statuses = rpc.call(
                "getSignatureStatuses",
                [[item["signature"] for item in batch], {"searchTransactionHistory": True}],
            )["value"]
            for item, status in zip(batch, statuses, strict=True):
                if status and status["err"]:
                    item["state"] = "failed"
                    save(journal)
                    raise RuntimeError("An existing buffer write failed; inspect before continuing")
                if status and status.get("confirmationStatus") == "finalized":
                    item.update(state="finalized", slot=status["slot"])
                elif status is None and height > item["last_valid_block_height"]:
                    item["state"] = "expired_unseen"
        save(journal)
        remaining = [item for item in journal["writes"] if item["state"] in ("signed", "submitted")]
        if not remaining:
            return
        if not wait or time.monotonic() >= deadline:
            raise RuntimeError("Known buffer signatures remain uncertain; do not sign replacements")
        time.sleep(5)


def main() -> None:
    rpc = PacedRpc()
    try:
        if rpc.call("getGenesisHash", []) != GENESIS:
            raise SystemExit("Not Devnet")
        payer = Keypair.from_json((BASE / "deployer-keypair.json").read_text())
        program = Keypair.from_json((BASE / "program-keypair.json").read_text()).pubkey()
        buffer = Keypair.from_json((BASE / "deploy-buffer-keypair.json").read_text()).pubkey()
        if (
            str(program) != "GMQUTTZRxaHwJpcd252iHx3P9eeuXRntP8c2p8vrcNs1"
            or rpc.account(program) is not None
        ):
            raise SystemExit("Unexpected or already allocated program; inspect before deployment")
        artifact = (BASE / "artifacts/streamquest.so").read_bytes()
        if hashlib.sha256(artifact).hexdigest() != ARTIFACT_HASH:
            raise SystemExit("Prepared artifact changed")
        journal = (
            json.loads(JOURNAL.read_text())
            if JOURNAL.exists()
            else {
                "cluster": "devnet",
                "buffer": str(buffer),
                "program_id": str(program),
                "artifact_sha256": ARTIFACT_HASH,
                "status": "uploading",
                "writes": [],
            }
        )
        if journal["buffer"] != str(buffer) or journal["artifact_sha256"] != ARTIFACT_HASH:
            raise SystemExit("Existing journal does not match this reviewed buffer")
        reconcile(rpc, journal, wait=True)
        account = rpc.account(buffer)
        if account is None or account["owner"] != str(LOADER) or account["executable"]:
            raise SystemExit("Expected an existing non-executable loader buffer")
        data = base64.b64decode(account["data"][0])
        if (
            len(data) != len(artifact) + 37
            or data[:5] != b"\x01\x00\x00\x00\x01"
            or data[5:37] != bytes(payer.pubkey())
        ):
            raise SystemExit("Unexpected buffer size, state or authority")
        offsets = [
            offset
            for offset in range(0, len(artifact), 900)
            if data[37 + offset : 37 + offset + 900] != artifact[offset : offset + 900]
        ]
        print(
            f"Inspected existing buffer: {len(offsets)} chunks differ; writing only those chunks at a paced rate.",
            flush=True,
        )
        latest = None
        latest_at = 0.0
        for index, offset in enumerate(offsets):
            if latest is None or index % 16 == 0 or time.monotonic() - latest_at > 12:
                latest = rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}])["value"]
                latest_at = time.monotonic()
            chunk = artifact[offset : offset + 900]
            # Stable loader-v3 Write encoding; simulation verifies it before the first write.
            instruction = Instruction(
                LOADER,
                struct.pack("<IIQ", 1, offset, len(chunk)) + chunk,
                [
                    AccountMeta(buffer, False, True),
                    AccountMeta(payer.pubkey(), True, False),
                ],
            )
            transaction = Transaction.new_signed_with_payer(
                [instruction], payer.pubkey(), [payer], Hash.from_string(latest["blockhash"])
            )
            payload = base64.b64encode(bytes(transaction)).decode()
            if index == 0:
                simulation = rpc.call(
                    "simulateTransaction",
                    [payload, {"encoding": "base64", "sigVerify": True, "commitment": "confirmed"}],
                )["value"]
                if simulation["err"]:
                    raise RuntimeError(f"Buffer-write simulation failed: {simulation['err']}")
            signature = str(transaction.signatures[0])
            item = {
                "signature": signature,
                "offset": offset,
                "bytes": len(chunk),
                "state": "signed",
                "last_valid_block_height": latest["lastValidBlockHeight"],
                "signed_at": datetime.now(timezone.utc).isoformat(),
            }
            journal["writes"].append(item)
            save(journal)
            received = rpc.call(
                "sendTransaction",
                [
                    payload,
                    {
                        "encoding": "base64",
                        "skipPreflight": False,
                        "preflightCommitment": "confirmed",
                        "maxRetries": 0,
                    },
                ],
            )
            if received != signature:
                raise RuntimeError("RPC returned an unexpected signature")
            item["state"] = "submitted"
            save(journal)
            if (index + 1) % 25 == 0:
                print(
                    f"Submitted {index + 1}/{len(offsets)} inspected missing chunks; signatures saved.",
                    flush=True,
                )
        reconcile(rpc, journal, wait=True)
        final_account = rpc.account(
            buffer, max((item.get("slot", 0) for item in journal["writes"]), default=0)
        )
        if final_account is None or base64.b64decode(final_account["data"][0])[37:] != artifact:
            raise RuntimeError("Finalized buffer bytes do not match; inspect before any deployment")
        journal["status"] = "buffer_complete"
        save(journal)
        print(
            "Finalized buffer SHA-256 matches the prepared artifact. No executable program deployment is claimed yet.",
            flush=True,
        )
    finally:
        rpc.client.close()


if __name__ == "__main__":
    main()
