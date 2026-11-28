"""Independently verify the new Devnet SOL demo against finalized RPC."""

import hashlib
import json
import struct
from datetime import datetime, timezone

import base58
from solders.pubkey import Pubkey

from deploy_devnet_sol import ATA, MINT, TOKEN, account_data, save
from devnet_readiness import GENESIS, ROOT
from resume_devnet_upload import PacedRpc

AMOUNT = 1_000_000


def token_address(owner: str) -> str:
    return str(
        Pubkey.find_program_address(
            [bytes(Pubkey.from_string(owner)), bytes(TOKEN), bytes(MINT)], ATA
        )[0]
    )


def exact_instruction(tx: dict, program: str, name: str) -> int:
    discriminator = hashlib.sha256(f"global:{name}".encode()).digest()[:8]
    matches = [
        index
        for index, item in enumerate(tx["transaction"]["message"]["instructions"])
        if item["programId"] == program
        and base58.b58decode(item.get("data", ""))[:8] == discriminator
    ]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one matching program instruction for {name}")
    return matches[0]


def transfers(tx: dict, index: int, source: str, authority: str) -> list[tuple[str, int]]:
    checked = []
    for group in tx["meta"].get("innerInstructions") or []:
        if group["index"] != index:
            continue
        for ix in group["instructions"]:
            parsed = ix.get("parsed", {})
            if ix.get("programId") != str(TOKEN) or parsed.get("type") != "transferChecked":
                continue
            info = parsed["info"]
            if (
                info["source"] != source
                or info["authority"] != authority
                or info["mint"] != str(MINT)
                or info["tokenAmount"]["decimals"] != 9
            ):
                raise RuntimeError("Unexpected checked SOL transfer")
            checked.append((info["destination"], int(info["tokenAmount"]["amount"])))
    return checked


def net_token_delta(tx: dict, address: str) -> int:
    accounts = tx["transaction"]["message"]["accountKeys"]
    index = next(i for i, row in enumerate(accounts) if row["pubkey"] == address)
    meta = tx["meta"]

    def amount(field: str) -> int:
        return next(
            (
                int(row["uiTokenAmount"]["amount"])
                for row in meta.get(field, [])
                if row["accountIndex"] == index and row["mint"] == str(MINT)
            ),
            0,
        )

    return amount("postTokenBalances") - amount("preTokenBalances")


def transaction(rpc: PacedRpc, receipt: dict) -> dict:
    tx = rpc.call(
        "getTransaction",
        [
            receipt["signature"],
            {
                "commitment": "finalized",
                "encoding": "jsonParsed",
                "maxSupportedTransactionVersion": 0,
            },
        ],
    )
    if (
        receipt["status"] != "finalized"
        or not tx
        or tx["meta"]["err"]
        or tx["slot"] != receipt["slot"]
    ):
        raise RuntimeError("Demo receipt does not match a successful finalized transaction")
    return tx


def audit(rpc: PacedRpc) -> dict:
    if rpc.call("getGenesisHash", []) != GENESIS:
        raise RuntimeError("Expected official Devnet")
    demo = json.loads((ROOT / "docs/DEVNET_SOL_DEMO_RESULTS.json").read_text())
    boot = json.loads((ROOT / "docs/DEVNET_SOL_BOOTSTRAP.json").read_text())
    program = boot["program_id"]
    if (
        demo["status"] != "complete"
        or demo["cluster"] != "devnet"
        or demo["program_id"] != program
        or boot["reward_mint"] != str(MINT)
        or demo["reward_mint"] != str(MINT)
    ):
        raise RuntimeError("Expected matching completed Devnet SOL results")
    cases = []
    if {case["scenario"] for case in demo["results"]} != {"success", "failure"}:
        raise RuntimeError("Expected the two SOL demo cases")
    viewers = [boot["viewer_a"], boot["viewer_b"]]
    for case in demo["results"]:
        scenario = case["scenario"]
        quest = case["quest_address"]
        vault = token_address(quest)
        account = rpc.account(Pubkey.from_string(quest))
        raw = account_data(account, Pubkey.from_string(program))
        balance = rpc.call("getTokenAccountBalance", [vault, {"commitment": "finalized"}])["value"]
        success = scenario == "success"
        if (
            raw[:8] != hashlib.sha256(b"account:Quest").digest()[:8]
            or str(Pubkey.from_bytes(raw[112:144])) != str(MINT)
            or struct.unpack_from("<QQ", raw, 208) != (2 * AMOUNT, 0)
            or struct.unpack_from("<H", raw, 228)[0] != 0
            or raw[286] != (6 if success else 7)
            or balance["amount"] != "0"
            or balance["decimals"] != 9
            or case["status"] != ("paid" if success else "refunded")
        ):
            raise RuntimeError("Unexpected finalized quest, fee, or vault state")
        deposits = []
        for index, viewer in enumerate(viewers):
            receipt = next(
                row for row in demo["receipts"] if row["label"] == f"{scenario}:fund:{index}"
            )
            tx = transaction(rpc, receipt)
            source = token_address(viewer)
            instruction = exact_instruction(tx, program, "fund_quest")
            if not any(
                key["pubkey"] == viewer and key["signer"]
                for key in tx["transaction"]["message"]["accountKeys"]
            ) or transfers(tx, instruction, source, viewer) != [(vault, AMOUNT)]:
                raise RuntimeError("Finalized deposit did not match its expected wallet and amount")
            deposits.append(
                {"signature": receipt["signature"], "wallet": viewer, "lamports": AMOUNT}
            )
        label = f"/quests/{case['api_quest_id']}/settlement"
        settlements = [row for row in demo["receipts"] if row["label"] == label]
        expected = (
            {token_address(boot["streamer"]): 2 * AMOUNT}
            if success
            else {token_address(viewer): AMOUNT for viewer in viewers}
        )
        payouts = []
        for receipt in settlements:
            tx = transaction(rpc, receipt)
            instruction = exact_instruction(
                tx, program, "settle_success" if success else "claim_refund"
            )
            for recipient, amount in transfers(tx, instruction, vault, quest):
                if (
                    expected.pop(recipient, None) != amount
                    or net_token_delta(tx, recipient) != amount
                ):
                    raise RuntimeError("Finalized settlement recipient or balance delta disagrees")
                payouts.append(
                    {
                        "signature": receipt["signature"],
                        "recipient_token": recipient,
                        "lamports": amount,
                    }
                )
        if expected or len(payouts) != (1 if success else 2):
            raise RuntimeError("Missing payout or individual refund")
        cases.append(
            {
                "scenario": scenario,
                "quest": quest,
                "status": case["status"],
                "outstanding_liability_lamports": 0,
                "vault_lamports_excluding_rent": 0,
                "deposits": deposits,
                "settlements": payouts,
            }
        )
    unwrap = next(item for item in demo["receipts"] if item["label"] == "success:unwrap")
    tx = transaction(rpc, unwrap)
    meta = tx["meta"]
    accounts = [item["pubkey"] for item in tx["transaction"]["message"]["accountKeys"]]
    streamer_index = accounts.index(boot["streamer"])
    token_index = accounts.index(token_address(boot["streamer"]))
    streamer_delta = meta["postBalances"][streamer_index] - meta["preBalances"][streamer_index]
    released = meta["preBalances"][token_index]
    if (
        accounts[0] != boot["streamer"]
        or meta["postBalances"][token_index] != 0
        or streamer_delta + meta["fee"] != released
        or released <= 2 * AMOUNT
    ):
        raise RuntimeError("Unwrapped payout and account rent did not reach the streamer")
    return {
        "cluster": "devnet",
        "program_id": program,
        "reward_mint": str(MINT),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "evidence_mode": demo["evidence_mode"],
        "cases": cases,
        "unwrap": {
            "signature": unwrap["signature"],
            "payout_lamports": 2 * AMOUNT,
            "rent_recovered": released - 2 * AMOUNT,
            "fee_lamports": meta["fee"],
        },
    }


if __name__ == "__main__":
    rpc = PacedRpc()
    try:
        save(ROOT / "docs/DEVNET_SOL_ACCEPTANCE.json", audit(rpc))
        print("Both SOL Devnet cases and the native SOL redemption passed finalized RPC audit.")
    finally:
        rpc.client.close()
