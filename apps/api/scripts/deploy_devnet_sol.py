"""Deploy and bootstrap the approved, separate SOL program using finalized Devnet RPC."""

import base64
import fcntl
import hashlib
import json
import os
import struct
import time
from datetime import datetime, timezone
from pathlib import Path

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.system_program import ID as SYSTEM, CreateAccountParams, TransferParams
from solders.system_program import create_account, transfer
from solders.sysvar import CLOCK, RENT
from solders.transaction import Transaction

from devnet_readiness import BASE as LEGACY_BASE
from devnet_readiness import GENESIS, ROOT
from resume_devnet_upload import LOADER, PacedRpc

BASE = ROOT / "blockchain/var/private-devnet-sol"
JOURNAL = BASE / "deployment-journal.json"
MINT = Pubkey.from_string("So11111111111111111111111111111111111111112")
TOKEN = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
ATA = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
LEGACY_PROGRAM = "GMQUTTZRxaHwJpcd252iHx3P9eeuXRntP8c2p8vrcNs1"
CHUNK_SIZE = 1000
ACTOR_LAMPORTS = 75_000_000
ACTORS = ("verifier", "coordinator", "streamer", "viewer-a", "viewer-b")


def save(path: Path, value: dict) -> None:
    temporary = path.with_suffix(".tmp")
    with temporary.open("w") as handle:
        json.dump(value, handle, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def key(name: str) -> Keypair:
    folder = LEGACY_BASE if name == "deployer" else BASE
    return Keypair.from_json((folder / f"{name}-keypair.json").read_text())


def account_data(account: dict | None, owner: Pubkey) -> bytes:
    if not account or account["owner"] != str(owner):
        raise RuntimeError(f"Expected account owned by {owner}")
    return base64.b64decode(account["data"][0], validate=True)


def confirm(rpc: PacedRpc, journal: dict) -> None:
    deadline = time.monotonic() + 180
    while True:
        pending = [item for item in journal["receipts"] if item["state"] in ("signed", "submitted")]
        if not pending:
            return
        height = rpc.call("getBlockHeight", [{"commitment": "finalized"}])
        for index in range(0, len(pending), 100):
            batch = pending[index : index + 100]
            result = rpc.call(
                "getSignatureStatuses",
                [[item["signature"] for item in batch], {"searchTransactionHistory": True}],
            )
            for item, status in zip(batch, result["value"], strict=True):
                if status and status.get("confirmationStatus") == "finalized":
                    item.update(
                        state="failed" if status["err"] else "finalized", slot=status["slot"]
                    )
                elif status is None and height > item["last_valid_block_height"]:
                    item["state"] = "expired_unseen"
        save(JOURNAL, journal)
        if any(item["state"] == "failed" for item in pending):
            raise RuntimeError(
                "A signed transaction failed on Devnet. Inspect the retained receipt."
            )
        if any(item["state"] in ("signed", "submitted") for item in pending):
            if time.monotonic() >= deadline:
                raise RuntimeError("Known signatures remain uncertain. Inspect before replacement.")
            time.sleep(5)


def latest(rpc: PacedRpc) -> dict:
    return rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}])["value"]


def send(
    rpc: PacedRpc,
    journal: dict,
    label: str,
    instructions: list[Instruction],
    signers: list[Keypair],
    blockhash: dict,
    *,
    simulate: bool,
) -> dict:
    transaction = Transaction.new_signed_with_payer(
        instructions, signers[0].pubkey(), signers, Hash.from_string(blockhash["blockhash"])
    )
    raw = bytes(transaction)
    if len(raw) > 1232:
        raise RuntimeError("Transaction exceeded the wire size limit")
    payload = base64.b64encode(raw).decode()
    if simulate:
        result = rpc.call(
            "simulateTransaction",
            [payload, {"encoding": "base64", "sigVerify": True, "commitment": "confirmed"}],
        )["value"]
        if result["err"]:
            raise RuntimeError(f"{label} simulation failed: {result['err']}; {result.get('logs')}")
    item = {
        "label": label,
        "signature": str(transaction.signatures[0]),
        "state": "signed",
        "recent_blockhash": blockhash["blockhash"],
        "last_valid_block_height": blockhash["lastValidBlockHeight"],
        "signed_at": datetime.now(timezone.utc).isoformat(),
    }
    journal["receipts"].append(item)
    save(JOURNAL, journal)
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
    if received != item["signature"]:
        raise RuntimeError("RPC returned an unexpected signature")
    item["state"] = "submitted"
    save(JOURNAL, journal)
    return item


def step(
    rpc: PacedRpc,
    journal: dict,
    label: str,
    instructions: list[Instruction],
    signers: list[Keypair],
) -> dict:
    existing = next((item for item in journal["receipts"] if item["label"] == label), None)
    if existing is not None:
        if existing["state"] != "finalized":
            raise RuntimeError(f"{label} has a prior attempt. Inspect it before any replacement.")
        return existing
    item = send(rpc, journal, label, instructions, signers, latest(rpc), simulate=True)
    confirm(rpc, journal)
    if item["state"] != "finalized":
        raise RuntimeError(f"{label} did not finalize. Preserve its signed receipt.")
    return item


def associated_token(payer: Pubkey, owner: Pubkey) -> Instruction:
    address = Pubkey.find_program_address([bytes(owner), bytes(TOKEN), bytes(MINT)], ATA)[0]
    return Instruction(
        ATA,
        b"\x01",
        [
            AccountMeta(payer, True, True),
            AccountMeta(address, False, True),
            AccountMeta(owner, False, False),
            AccountMeta(MINT, False, False),
            AccountMeta(SYSTEM, False, False),
            AccountMeta(TOKEN, False, False),
        ],
    )


def run(rpc: PacedRpc) -> None:
    if rpc.call("getGenesisHash", []) != GENESIS:
        raise RuntimeError("Expected official Solana Devnet")
    manifest = json.loads((BASE / "artifact-manifest.json").read_text())
    artifact = (BASE / "artifacts/streamquest.so").read_bytes()
    payer, program, buffer = (key(name) for name in ("deployer", "program", "deploy-buffer"))
    owner, program_id, buffer_address = payer.pubkey(), program.pubkey(), buffer.pubkey()
    if (
        manifest["cluster"] != "devnet"
        or manifest["reward_mint"] != str(MINT)
        or manifest["payer"] != str(owner)
        or manifest["program_id"] != str(program_id)
        or str(program_id) == LEGACY_PROGRAM
        or manifest["bytes"] != len(artifact)
        or manifest["sha256"] != hashlib.sha256(artifact).hexdigest()
    ):
        raise RuntimeError("Unexpected program, artifact or mint")
    journal = (
        json.loads(JOURNAL.read_text())
        if JOURNAL.exists()
        else {
            "manifest": manifest,
            "buffer": str(buffer_address),
            "receipts": [],
        }
    )
    if journal["manifest"] != manifest or journal["buffer"] != str(buffer_address):
        raise RuntimeError("Journal belongs to another release")
    confirm(rpc, journal)
    if any(item["state"] == "failed" for item in journal["receipts"]):
        raise RuntimeError("A previous write failed. Inspect it before continuing.")

    native = account_data(rpc.account(MINT), TOKEN)
    if len(native) != 82 or native[44:46] != b"\x09\x01":
        raise RuntimeError("Unexpected finalized wrapped SOL mint")
    data_address = Pubkey.find_program_address([bytes(program_id)], LOADER)[0]
    info = rpc.account(program_id)
    if info is None:
        rent = [
            rpc.call("getMinimumBalanceForRentExemption", [length])
            for length in (len(artifact) + 37, len(artifact) + 45, 36)
        ]
        balance = rpc.call("getBalance", [str(owner), {"commitment": "finalized"}])["value"]
        budget = sum(rent) + 600_000_000
        print(f"Devnet balance {balance} lamports; conservative budget {budget}.", flush=True)
        if balance < budget:
            raise RuntimeError("Insufficient finalized Devnet SOL for this release")
        step(
            rpc,
            journal,
            "allocate buffer",
            [
                create_account(
                    CreateAccountParams(
                        from_pubkey=owner,
                        to_pubkey=buffer_address,
                        lamports=rent[0],
                        space=len(artifact) + 37,
                        owner=LOADER,
                    )
                ),
                Instruction(
                    LOADER,
                    struct.pack("<I", 0),
                    [
                        AccountMeta(buffer_address, False, True),
                        AccountMeta(owner, False, False),
                    ],
                ),
            ],
            [payer, buffer],
        )
        complete_buffer(rpc, journal, artifact, payer, buffer_address)
        step(
            rpc,
            journal,
            "deploy program",
            [
                create_account(
                    CreateAccountParams(
                        from_pubkey=owner,
                        to_pubkey=program_id,
                        lamports=rent[2],
                        space=36,
                        owner=LOADER,
                    )
                ),
                Instruction(
                    LOADER,
                    struct.pack("<IQ", 2, len(artifact)),
                    [
                        AccountMeta(owner, True, True),
                        AccountMeta(data_address, False, True),
                        AccountMeta(program_id, False, True),
                        AccountMeta(buffer_address, False, True),
                        AccountMeta(RENT, False, False),
                        AccountMeta(CLOCK, False, False),
                        AccountMeta(SYSTEM, False, False),
                        AccountMeta(owner, True, False),
                    ],
                ),
            ],
            [payer, program],
        )
        info = rpc.account(program_id)
    deploy = next((r for r in journal["receipts"] if r["label"] == "deploy program"), None)
    program_bytes = account_data(info, LOADER)
    data = account_data(rpc.account(data_address), LOADER)
    if (
        deploy is None
        or deploy["state"] != "finalized"
        or not info["executable"]
        or program_bytes != struct.pack("<I", 2) + bytes(data_address)
        or len(data) != 45 + len(artifact)
        or data[:4] != struct.pack("<I", 3)
        or data[12:45] != b"\x01" + bytes(owner)
        or data[45:] != artifact
        or rpc.account(buffer_address) is not None
    ):
        raise RuntimeError("Finalized program or ProgramData does not match the signed deployment")
    save(
        ROOT / "docs/DEVNET_SOL_DEPLOYMENT.json",
        {
            **manifest,
            "genesis_hash": GENESIS,
            "program_data": str(data_address),
            "buffer": str(buffer_address),
            "buffer_closed": True,
            "program_executable": True,
            "deployed_bytes_match": True,
            "deployment": deploy,
        },
    )
    print(f"Finalized new SOL program {program_id}; byte hash verified.", flush=True)
    bootstrap(rpc, journal, payer, program_id, data_address)


def complete_buffer(
    rpc: PacedRpc, journal: dict, artifact: bytes, payer: Keypair, address: Pubkey
) -> None:
    owner = payer.pubkey()
    latest_slot = max((item.get("slot", 0) for item in journal["receipts"]), default=0)
    data = account_data(rpc.account(address, latest_slot), LOADER)
    if len(data) != len(artifact) + 37 or data[:37] != b"\x01\x00\x00\x00\x01" + bytes(owner):
        raise RuntimeError("Unexpected buffer state or authority")
    offsets = [
        i
        for i in range(0, len(artifact), CHUNK_SIZE)
        if data[37 + i : 37 + i + CHUNK_SIZE] != artifact[i : i + CHUNK_SIZE]
    ]
    finalized = {item["label"] for item in journal["receipts"] if item["state"] == "finalized"}
    if any(f"write {offset}" in finalized for offset in offsets):
        raise RuntimeError("A finalized upload receipt disagrees with the buffer bytes")
    print(f"Review found {len(offsets)} missing upload chunks.", flush=True)
    for index, offset in enumerate(offsets):
        if index % 12 == 0:
            blockhash = latest(rpc)
        chunk = artifact[offset : offset + CHUNK_SIZE]
        send(
            rpc,
            journal,
            f"write {offset}",
            [
                Instruction(
                    LOADER,
                    struct.pack("<IIQ", 1, offset, len(chunk)) + chunk,
                    [AccountMeta(address, False, True), AccountMeta(owner, True, False)],
                )
            ],
            [payer],
            blockhash,
            simulate=index == 0,
        )
        if (index + 1) % 50 == 0:
            print(f"Submitted {index + 1}/{len(offsets)} upload chunks.", flush=True)
    confirm(rpc, journal)
    latest_slot = max((item.get("slot", 0) for item in journal["receipts"]), default=0)
    if account_data(rpc.account(address, latest_slot), LOADER)[37:] != artifact:
        raise RuntimeError(
            "Finalized bytes differ. Inspect the journal and buffer before continuing."
        )
    print("Finalized upload matches the artifact.", flush=True)


def bootstrap(rpc: PacedRpc, journal: dict, payer: Keypair, program: Pubkey, data: Pubkey) -> None:
    owner = payer.pubkey()
    actors = {name: key(name).pubkey() for name in ACTORS}
    config = Pubkey.find_program_address([b"config"], program)[0]
    init = step(
        rpc,
        journal,
        "initialize SOL config",
        [
            Instruction(
                program,
                hashlib.sha256(b"global:initialize_config").digest()[:8]
                + bytes(actors["verifier"])
                + bytes(actors["coordinator"])
                + bytes(owner)
                + b"\x00\x00",
                [
                    AccountMeta(owner, True, True),
                    AccountMeta(program, False, False),
                    AccountMeta(data, False, False),
                    AccountMeta(config, False, True),
                    AccountMeta(MINT, False, False),
                    AccountMeta(SYSTEM, False, False),
                ],
            )
        ],
        [payer],
    )
    raw = account_data(rpc.account(config), program)
    expected = (
        hashlib.sha256(b"account:PlatformConfig").digest()[:8]
        + bytes(owner)
        + bytes(actors["verifier"])
        + bytes(actors["coordinator"])
        + bytes(owner)
        + bytes(MINT)
        + b"\x00\x00\x00"
    )
    if len(raw) != 172 or raw[:171] != expected:
        raise RuntimeError("Finalized platform config does not match the approved SOL mode")
    funded = step(
        rpc,
        journal,
        "fund and prepare demo actors",
        [
            transfer(TransferParams(from_pubkey=owner, to_pubkey=actor, lamports=ACTOR_LAMPORTS))
            for actor in actors.values()
        ]
        + [
            associated_token(owner, who)
            for who in (owner, actors["streamer"], actors["viewer-a"], actors["viewer-b"])
        ],
        [payer],
    )
    save(
        ROOT / "docs/DEVNET_SOL_BOOTSTRAP.json",
        {
            "cluster": "devnet",
            "program_id": str(program),
            "reward_mint": str(MINT),
            "reward_decimals": 9,
            "config": str(config),
            "platform_fee_bps": 0,
            **{name.replace("-", "_"): str(who) for name, who in actors.items()},
            "signatures": [init["signature"], funded["signature"]],
            "receipts": {"config": init, "actors": funded},
        },
    )
    print(f"Finalized SOL config {config}; isolated demo actors funded.", flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    with (BASE / "deployment.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        rpc = PacedRpc()
        try:
            run(rpc)
        finally:
            rpc.client.close()
