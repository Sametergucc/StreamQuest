import base64
import hashlib
import struct
from datetime import datetime, timezone

import base58
import httpx
from fastapi import HTTPException
from solders.pubkey import Pubkey

from app.config import reward_decimals
from app.models import Intent, Quest, User

TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
ATA_PROGRAM = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
FUND_DISCRIMINATOR = hashlib.sha256(b"global:fund_quest").digest()[:8]
QUEST_STATUSES = (
    "created",
    "funded",
    "selected",
    "accepted",
    "verified_success",
    "refundable",
    "paid",
    "refunded",
)
ACTION_DISCRIMINATORS = {
    "select": hashlib.sha256(b"global:select_quest").digest()[:8],
    "mark_refundable": hashlib.sha256(b"global:mark_refundable").digest()[:8],
    "accept": hashlib.sha256(b"global:accept_quest").digest()[:8],
    "reject": hashlib.sha256(b"global:reject_quest").digest()[:8],
}
ACTION_STATUSES = {
    "select": "selected",
    "mark_refundable": "refundable",
    "accept": "accepted",
    "reject": "refundable",
}
SUBMIT_VERIFICATION_DISCRIMINATOR = hashlib.sha256(b"global:submit_verification").digest()[:8]
EXPIRE_QUEST_DISCRIMINATOR = hashlib.sha256(b"global:expire_quest").digest()[:8]


def quest_pda(creator: str, quest_id: int, program_id: str) -> str:
    return str(
        Pubkey.find_program_address(
            [b"quest", bytes(Pubkey.from_string(creator)), struct.pack("<Q", quest_id)],
            Pubkey.from_string(program_id),
        )[0]
    )


def contribution_pda(quest: str, wallet: str, program_id: str) -> str:
    return str(
        Pubkey.find_program_address(
            [b"contribution", bytes(Pubkey.from_string(quest)), bytes(Pubkey.from_string(wallet))],
            Pubkey.from_string(program_id),
        )[0]
    )


def vault_address(quest: str, mint: str) -> str:
    return str(
        Pubkey.find_program_address(
            [
                bytes(Pubkey.from_string(quest)),
                bytes(Pubkey.from_string(TOKEN_PROGRAM)),
                bytes(Pubkey.from_string(mint)),
            ],
            ATA_PROGRAM,
        )[0]
    )


def config_address(program_id: str) -> str:
    return str(Pubkey.find_program_address([b"config"], Pubkey.from_string(program_id))[0])


def parse_quest_account(account: dict, program_id: str, quest: Quest) -> dict:
    value = account.get("value") if account else None
    if not value or value.get("owner") != program_id:
        raise HTTPException(422, "Quest account missing or wrong owner")
    try:
        raw = base64.b64decode(value["data"][0], validate=True)
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(422, "Quest account data is invalid") from exc
    if (
        len(raw) < 288
        or raw[:8] != hashlib.sha256(b"account:Quest").digest()[:8]
        or struct.unpack_from("<Q", raw, 8)[0] != quest.quest_id
        or str(Pubkey.from_bytes(raw[16:48])) != quest.creator_wallet
        or str(Pubkey.from_bytes(raw[48:80])) != quest.streamer_wallet
        or raw[144:176].hex() != quest.rules_hash
        or raw[286] >= len(QUEST_STATUSES)
    ):
        raise HTTPException(422, "Quest account does not match metadata")
    return {
        "status": QUEST_STATUSES[raw[286]],
        "verifier_wallet": str(Pubkey.from_bytes(raw[80:112])),
        "mint": str(Pubkey.from_bytes(raw[112:144])),
        "evidence_hash": raw[176:208].hex(),
        "funding_deadline": datetime.fromtimestamp(
            struct.unpack_from("<q", raw, 238)[0], timezone.utc
        ),
        "selection_deadline": datetime.fromtimestamp(
            struct.unpack_from("<q", raw, 246)[0], timezone.utc
        ),
        "acceptance_deadline": datetime.fromtimestamp(
            struct.unpack_from("<q", raw, 254)[0], timezone.utc
        ),
        "completion_deadline": datetime.fromtimestamp(
            struct.unpack_from("<q", raw, 262)[0], timezone.utc
        ),
        "verification_deadline": datetime.fromtimestamp(
            struct.unpack_from("<q", raw, 270)[0], timezone.utc
        ),
        "accepted_at": datetime.fromtimestamp(struct.unpack_from("<q", raw, 278)[0], timezone.utc),
        "total_funded": struct.unpack_from("<Q", raw, 208)[0],
        "outstanding_liability": struct.unpack_from("<Q", raw, 216)[0],
        "fee_bps": struct.unpack_from("<H", raw, 228)[0],
    }


def _parse_platform_config(account: dict, program_id: str) -> dict:
    value = account.get("value") if account else None
    if not value or value.get("owner") != program_id:
        raise HTTPException(422, "Platform config account missing or wrong owner")
    try:
        raw = base64.b64decode(value["data"][0], validate=True)
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(422, "Platform config account data is invalid") from exc
    if len(raw) < 172 or raw[:8] != hashlib.sha256(b"account:PlatformConfig").digest()[:8]:
        raise HTTPException(422, "Platform config account data is invalid")
    return {
        "authorized_verifier": str(Pubkey.from_bytes(raw[40:72])),
        "fee_recipient": str(Pubkey.from_bytes(raw[104:136])),
        "reward_mint": str(Pubkey.from_bytes(raw[136:168])),
    }


async def get_finalized_quest_state(url: str, program_id: str, mint: str, quest: Quest) -> dict:
    account = await rpc(
        url,
        "getAccountInfo",
        [quest.onchain_address, {"encoding": "base64", "commitment": "finalized"}],
    )
    state = parse_quest_account(account, program_id, quest)
    if state["mint"] != mint or state["total_funded"] < quest.total_base_units:
        raise HTTPException(422, "Finalized quest financial metadata does not match the API")
    return state


async def get_finalized_verifier_config(url: str, program_id: str, mint: str) -> dict:
    address = config_address(program_id)
    account = await rpc(
        url,
        "getAccountInfo",
        [address, {"encoding": "base64", "commitment": "finalized"}],
    )
    config = _parse_platform_config(account, program_id)
    if config["reward_mint"] != mint:
        raise HTTPException(422, "Program reward mint does not match API configuration")
    return config


async def verify_verification_action(
    url: str,
    program_id: str,
    mint: str,
    quest: Quest,
    actor_wallet: str,
    evidence_hash: str,
    expected_success: bool,
    signature: str,
):
    tx = await rpc(
        url,
        "getTransaction",
        [
            signature,
            {
                "encoding": "jsonParsed",
                "commitment": "finalized",
                "maxSupportedTransactionVersion": 0,
            },
        ],
    )
    if tx is None:
        return None
    if tx.get("meta", {}).get("err") is not None:
        raise HTTPException(422, "Verification transaction failed")
    message = tx["transaction"]["message"]
    if not any(
        isinstance(key, dict) and key.get("pubkey") == actor_wallet and key.get("signer")
        for key in message.get("accountKeys", [])
    ):
        raise HTTPException(422, "Authorized verifier did not sign")
    expected_config = config_address(program_id)
    expected_hash = bytes.fromhex(evidence_hash)
    found = False
    for instruction in message.get("instructions", []):
        if instruction.get("programId") != program_id:
            continue
        try:
            data = base58.b58decode(instruction["data"])
        except (KeyError, ValueError):
            continue
        if (
            len(data) == 41
            and data[:8] == SUBMIT_VERIFICATION_DISCRIMINATOR
            and data[8:40] == expected_hash
            and data[40] == int(expected_success)
            and all(
                account in instruction.get("accounts", [])
                for account in (expected_config, actor_wallet, quest.onchain_address)
            )
        ):
            found = True
            break
    if not found:
        raise HTTPException(422, "Transaction does not contain the requested verification")
    config_account = await rpc(
        url,
        "getAccountInfo",
        [expected_config, {"encoding": "base64", "commitment": "finalized"}],
    )
    config = _parse_platform_config(config_account, program_id)
    if config["authorized_verifier"] != actor_wallet or config["reward_mint"] != mint:
        raise HTTPException(422, "Verifier or reward mint does not match finalized program config")
    state = await get_finalized_quest_state(url, program_id, mint, quest)
    if state["verifier_wallet"] != actor_wallet:
        raise HTTPException(422, "Quest is assigned to a different verifier")
    if state["evidence_hash"] != evidence_hash:
        raise HTTPException(422, "Finalized quest account stores a different evidence hash")
    if state["status"] != ("verified_success" if expected_success else "refundable"):
        raise HTTPException(422, "Finalized quest state does not match the verification result")
    if tx.get("blockTime") is not None and tx["blockTime"] >= int(
        state["verification_deadline"].timestamp()
    ):
        raise HTTPException(422, "Verification transaction was finalized after its deadline")
    return tx["slot"], state


async def verify_verification_expiry(
    url: str, program_id: str, mint: str, quest: Quest, signature: str
):
    tx = await rpc(
        url,
        "getTransaction",
        [
            signature,
            {
                "encoding": "jsonParsed",
                "commitment": "finalized",
                "maxSupportedTransactionVersion": 0,
            },
        ],
    )
    if tx is None:
        return None
    if tx.get("meta", {}).get("err") is not None:
        raise HTTPException(422, "Quest expiry transaction failed")
    message = tx["transaction"]["message"]
    if not any(
        isinstance(key, dict) and key.get("signer") for key in message.get("accountKeys", [])
    ):
        raise HTTPException(422, "Expiry transaction has no signer")
    found = False
    for instruction in message.get("instructions", []):
        if instruction.get("programId") != program_id:
            continue
        try:
            data = base58.b58decode(instruction["data"])
        except (KeyError, ValueError):
            continue
        if data == EXPIRE_QUEST_DISCRIMINATOR and quest.onchain_address in instruction.get(
            "accounts", []
        ):
            found = True
            break
    if not found:
        raise HTTPException(422, "Transaction does not expire this quest")
    state = await get_finalized_quest_state(url, program_id, mint, quest)
    if state["status"] != "refundable":
        raise HTTPException(422, "Expired quest is not refundable on chain")
    if tx.get("blockTime") is not None and tx["blockTime"] < int(
        state["verification_deadline"].timestamp()
    ):
        raise HTTPException(
            422, "Quest expiry transaction was finalized before the verification deadline"
        )
    return tx["slot"], state


async def rpc(url: str, method: str, params: list):
    try:
        async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
            response = await client.post(
                url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
            )
            response.raise_for_status()
            body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, "Solana RPC unavailable") from exc
    if "error" in body:
        raise HTTPException(503, "Solana RPC error")
    return body.get("result")


async def verify_funding(
    url: str, program_id: str, mint: str, signature: str, quest: Quest, user: User, intent: Intent
):
    tx = await rpc(
        url,
        "getTransaction",
        [
            signature,
            {
                "encoding": "jsonParsed",
                "commitment": "finalized",
                "maxSupportedTransactionVersion": 0,
            },
        ],
    )
    if tx is None:
        return None
    if tx.get("meta", {}).get("err") is not None:
        raise HTTPException(422, "Transaction failed")
    message = tx["transaction"]["message"]
    if not any(
        isinstance(x, dict) and x.get("pubkey") == user.wallet and x.get("signer")
        for x in message["accountKeys"]
    ):
        raise HTTPException(422, "Contributor did not sign")
    vault = vault_address(quest.onchain_address, mint)
    contribution = contribution_pda(quest.onchain_address, user.wallet, program_id)
    fund_index = None
    for index, instruction in enumerate(message["instructions"]):
        if instruction.get("programId") != program_id:
            continue
        try:
            data = base58.b58decode(instruction["data"])
        except (KeyError, ValueError):
            continue
        if len(data) != 16 or data[:8] != FUND_DISCRIMINATOR:
            continue
        if struct.unpack("<Q", data[8:])[0] != intent.amount:
            continue
        accounts = instruction.get("accounts", [])
        if all(
            k in accounts for k in (user.wallet, quest.onchain_address, contribution, vault, mint)
        ):
            fund_index = index
            break
    if fund_index is None:
        raise HTTPException(422, "Funding instruction does not match intent")
    transfers = [
        ix.get("parsed", {}).get("info", {})
        for group in tx["meta"].get("innerInstructions", [])
        if group.get("index") == fund_index
        for ix in group.get("instructions", [])
        if ix.get("programId") == TOKEN_PROGRAM
        and ix.get("parsed", {}).get("type") == "transferChecked"
    ]
    if not any(
        t.get("authority") == user.wallet
        and t.get("destination") == vault
        and t.get("mint") == mint
        and t.get("tokenAmount", {}).get("decimals") == reward_decimals(mint)
        and t.get("tokenAmount", {}).get("amount") == str(intent.amount)
        for t in transfers
    ):
        raise HTTPException(422, "SPL transfer does not match intent")
    account = await rpc(
        url,
        "getAccountInfo",
        [quest.onchain_address, {"encoding": "base64", "commitment": "finalized"}],
    )
    state = parse_quest_account(account, program_id, quest)
    if state["mint"] != mint:
        raise HTTPException(422, "Quest account does not match metadata")
    total = state["total_funded"]
    if total < intent.amount:
        raise HTTPException(422, "Quest financial state invalid")
    return (
        tx["slot"],
        fund_index,
        total,
        state["status"],
        state["funding_deadline"],
        state["selection_deadline"],
        state["acceptance_deadline"],
        tx.get("blockTime"),
    )


async def verify_quest_action(
    url: str,
    program_id: str,
    mint: str,
    quest: Quest,
    actor_wallet: str,
    action: str,
    signature: str,
):
    if action not in ACTION_DISCRIMINATORS:
        raise HTTPException(422, "Unsupported quest action")
    tx = await rpc(
        url,
        "getTransaction",
        [
            signature,
            {
                "encoding": "jsonParsed",
                "commitment": "finalized",
                "maxSupportedTransactionVersion": 0,
            },
        ],
    )
    if tx is None:
        return None
    if tx.get("meta", {}).get("err") is not None:
        raise HTTPException(422, "Quest action transaction failed")
    message = tx["transaction"]["message"]
    if not any(
        isinstance(key, dict) and key.get("pubkey") == actor_wallet and key.get("signer")
        for key in message.get("accountKeys", [])
    ):
        raise HTTPException(422, "Authorized wallet did not sign the quest action")
    expected_accounts = (
        [config_address(program_id), actor_wallet, quest.onchain_address]
        if action in ("select", "mark_refundable")
        else [actor_wallet, quest.onchain_address]
    )
    found = False
    for instruction in message.get("instructions", []):
        if instruction.get("programId") != program_id:
            continue
        try:
            data = base58.b58decode(instruction["data"])
        except (KeyError, ValueError):
            continue
        if data != ACTION_DISCRIMINATORS[action]:
            continue
        accounts = instruction.get("accounts", [])
        if all(account in accounts for account in expected_accounts):
            found = True
            break
    if not found:
        raise HTTPException(422, "Transaction does not contain the requested quest action")
    account = await rpc(
        url,
        "getAccountInfo",
        [quest.onchain_address, {"encoding": "base64", "commitment": "finalized"}],
    )
    state = parse_quest_account(account, program_id, quest)
    if state["mint"] != mint or state["total_funded"] < quest.total_base_units:
        raise HTTPException(422, "Finalized quest financial metadata does not match the API")
    if state["status"] != ACTION_STATUSES[action]:
        raise HTTPException(422, "Finalized quest state does not match the requested action")
    return tx["slot"], state
