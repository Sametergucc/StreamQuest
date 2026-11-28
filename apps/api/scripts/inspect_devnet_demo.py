"""Inspect an interrupted payout; prove expiry before permitting a replacement signature."""

import base64
import hashlib
import json
import re
import struct
import sys
import time
from datetime import datetime, timezone

import base58
from solders.pubkey import Pubkey

from devnet_readiness import BASE, GENESIS, ROOT, rpc


def main() -> None:
    if rpc("getGenesisHash", []) != GENESIS:
        raise SystemExit("Not Devnet")
    journal = json.loads((BASE / "demo-journal.json").read_text())
    pending = [item for item in journal["receipts"] if item["status"] == "signed"]
    if len(pending) != 1 or not pending[0]["label"].endswith("/settlement"):
        raise SystemExit(
            "This inspection supports one interrupted settlement; inspect other states separately"
        )
    receipt = pending[0]
    signature = receipt["signature"]
    transaction = rpc(
        "getTransaction",
        [
            signature,
            {"encoding": "json", "commitment": "finalized", "maxSupportedTransactionVersion": 0},
        ],
    )
    status = rpc("getSignatureStatuses", [[signature], {"searchTransactionHistory": True}])[
        "value"
    ][0]
    if transaction is not None or status is not None:
        raise SystemExit(
            "Existing transaction is visible; reconcile that signature instead of issuing a replacement"
        )
    guard_path = BASE / "demo-expiry-guard.json"
    if not guard_path.exists():
        # A fresh hash observed after the old sender stopped expires after all older hashes.
        marker = rpc("getLatestBlockhash", [{"commitment": "confirmed"}])
        guard_path.write_text(
            json.dumps(
                {
                    "signature": signature,
                    "blockhash": marker["value"]["blockhash"],
                    "last_valid_block_height": marker["value"]["lastValidBlockHeight"],
                    "context_slot": marker["context"]["slot"],
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                indent=2,
            )
        )
    guard = json.loads(guard_path.read_text())
    if guard["signature"] != signature:
        raise SystemExit("Saved expiry guard belongs to a different signature")
    deadline = time.monotonic() + (900 if "--wait-for-expiry" in sys.argv else 0)
    while True:
        height = rpc("getBlockHeight", [{"commitment": "finalized"}])
        valid = rpc("isBlockhashValid", [guard["blockhash"], {"commitment": "finalized"}])["value"]
        if height > guard["last_valid_block_height"] and not valid:
            break
        if time.monotonic() >= deadline:
            raise SystemExit(
                "Expiry is not proved yet. Run with --wait-for-expiry; no transfer was submitted"
            )
        print(
            f"Read-only expiry guard: {max(0, guard['last_valid_block_height'] - height + 1)} finalized blocks remaining.",
            flush=True,
        )
        time.sleep(10)
    if (
        rpc("getSignatureStatuses", [[signature], {"searchTransactionHistory": True}])["value"][0]
        is not None
        or rpc(
            "getTransaction",
            [
                signature,
                {
                    "encoding": "json",
                    "commitment": "finalized",
                    "maxSupportedTransactionVersion": 0,
                },
            ],
        )
        is not None
    ):
        raise SystemExit("Original transaction became visible; reconcile its actual signature")
    create_signature = next(
        item["signature"] for item in journal["receipts"] if item["label"] == "success:create"
    )
    created = rpc(
        "getTransaction",
        [
            create_signature,
            {"encoding": "json", "commitment": "finalized", "maxSupportedTransactionVersion": 0},
        ],
    )
    if created is None or created["meta"]["err"]:
        raise SystemExit("Original quest creation is unavailable")
    idl = json.loads((ROOT / "blockchain/target/idl/streamquest.json").read_text())
    definition = next(
        item for item in idl["instructions"] if item["name"] in ("create_quest", "createQuest")
    )
    quest_index = next(
        index for index, account in enumerate(definition["accounts"]) if account["name"] == "quest"
    )
    message = created["transaction"]["message"]
    instruction = next(
        item
        for item in message["instructions"]
        if message["accountKeys"][item["programIdIndex"]] == journal["program_id"]
        and base58.b58decode(item["data"])[:8] == bytes(definition["discriminator"])
    )
    quest_address = message["accountKeys"][instruction["accounts"][quest_index]]
    account = rpc(
        "getAccountInfo", [quest_address, {"encoding": "base64", "commitment": "finalized"}]
    )["value"]
    if account is None or account["owner"] != journal["program_id"]:
        raise SystemExit("Original Quest account is unavailable or has the wrong owner")
    raw = base64.b64decode(account["data"][0])
    bootstrap = json.loads((ROOT / "docs/DEVNET_BOOTSTRAP.json").read_text())
    if (
        len(raw) < 288
        or raw[:8] != hashlib.sha256(b"account:Quest").digest()[:8]
        or str(Pubkey.from_bytes(raw[112:144])) != bootstrap["reward_mint"]
        or str(Pubkey.from_bytes(raw[48:80])) != bootstrap["streamer"]
    ):
        raise SystemExit("Quest data differs from the reviewed demo")
    token = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
    ata = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
    mint = Pubkey.from_string(bootstrap["reward_mint"])

    def balance(owner: str) -> str:
        address = Pubkey.find_program_address(
            [bytes(Pubkey.from_string(owner)), bytes(token), bytes(mint)], ata
        )[0]
        return rpc("getTokenAccountBalance", [str(address), {"commitment": "finalized"}])["value"][
            "amount"
        ]

    vault = balance(quest_address)
    streamer_balance = balance(bootstrap["streamer"])
    if (
        raw[286] != 4
        or vault != "2000000"
        or struct.unpack_from("<Q", raw, 208)[0] != 2000000
        or struct.unpack_from("<H", raw, 228)[0] != 0
    ):
        raise SystemExit(
            "Quest is not the expected unpaid verified-success escrow; reconcile actual state"
        )
    quest_id = re.fullmatch(r"/quests/([^/]+)/settlement", receipt["label"])
    if quest_id is None:
        raise SystemExit("Unexpected settlement receipt label")
    report = {
        "cluster": "devnet",
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "program_id": journal["program_id"],
        "reward_mint": bootstrap["reward_mint"],
        "signature": signature,
        "original_transaction_found": False,
        "expiry_confirmed": True,
        "expiry_guard": guard,
        "guard_finalized_height": height,
        "success_quest_id": quest_id[1],
        "quest_address": quest_address,
        "quest_status": "verified_success",
        "vault_base_units": vault,
        "streamer_before_payout_base_units": streamer_balance,
    }
    (ROOT / "docs/DEVNET_DEMO_RECOVERY.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
