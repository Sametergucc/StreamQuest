import asyncio
import base64
import hashlib
import struct
from datetime import datetime, timezone
from types import SimpleNamespace

import base58
import pytest
from fastapi import HTTPException
from solders.keypair import Keypair

from app import chain
from app.config import NATIVE_SOL_MINT, reward_decimals


def fixture(mint=None):
    creator = str(Keypair().pubkey())
    contributor = str(Keypair().pubkey())
    streamer = str(Keypair().pubkey())
    verifier = str(Keypair().pubkey())
    mint = mint or str(Keypair().pubkey())
    program = str(Keypair().pubkey())
    quest_address = chain.quest_pda(creator, 42, program)
    quest = SimpleNamespace(
        onchain_address=quest_address,
        creator_wallet=creator,
        streamer_wallet=streamer,
        verifier_wallet=verifier,
        quest_id=42,
        rules_hash="07" * 32,
        total_base_units=1_250_000,
    )
    user = SimpleNamespace(wallet=contributor)
    intent = SimpleNamespace(amount=1_250_000)
    vault = chain.vault_address(quest_address, mint)
    contribution = chain.contribution_pda(quest_address, contributor, program)
    raw = bytearray(288)
    raw[:8] = hashlib.sha256(b"account:Quest").digest()[:8]
    struct.pack_into("<Q", raw, 8, 42)
    raw[16:48] = base58.b58decode(creator)
    raw[48:80] = base58.b58decode(streamer)
    raw[80:112] = base58.b58decode(verifier)
    raw[112:144] = base58.b58decode(mint)
    raw[144:176] = bytes.fromhex(quest.rules_hash)
    struct.pack_into("<Q", raw, 208, 1_250_000)
    struct.pack_into("<Q", raw, 216, 1_250_000)
    struct.pack_into("<H", raw, 228, 250)
    struct.pack_into("<q", raw, 238, 1_700_000_000)
    struct.pack_into("<q", raw, 246, 1_700_000_600)
    struct.pack_into("<q", raw, 254, 1_700_000_900)
    struct.pack_into("<q", raw, 262, 1_700_001_000)
    struct.pack_into("<q", raw, 270, 1_700_001_600)
    struct.pack_into("<q", raw, 278, 1_700_000_000)
    raw[286] = 1
    tx = {
        "slot": 123,
        "blockTime": 1_700_000_010,
        "meta": {
            "err": None,
            "innerInstructions": [
                {
                    "index": 0,
                    "instructions": [
                        {
                            "programId": chain.TOKEN_PROGRAM,
                            "parsed": {
                                "type": "transferChecked",
                                "info": {
                                    "authority": contributor,
                                    "destination": vault,
                                    "mint": mint,
                                    "tokenAmount": {
                                        "amount": str(intent.amount), "decimals": reward_decimals(mint)
                                    },
                                },
                            },
                        }
                    ],
                }
            ],
        },
        "transaction": {
            "message": {
                "accountKeys": [{"pubkey": contributor, "signer": True}],
                "instructions": [
                    {
                        "programId": program,
                        "data": base58.b58encode(
                            chain.FUND_DISCRIMINATOR + struct.pack("<Q", intent.amount)
                        ).decode(),
                        "accounts": [contributor, quest_address, contribution, vault, mint],
                    }
                ],
            }
        },
    }
    account = {"value": {"owner": program, "data": [base64.b64encode(raw).decode(), "base64"]}}
    return program, mint, quest, user, intent, tx, account


def run(monkeypatch, tx, account, program, mint, quest, user, intent):
    async def fake_rpc(_url, method, _params):
        return tx if method == "getTransaction" else account

    monkeypatch.setattr(chain, "rpc", fake_rpc)
    return asyncio.run(
        chain.verify_funding("http://unused", program, mint, "signature", quest, user, intent)
    )


@pytest.mark.parametrize("configured_mint", [None, NATIVE_SOL_MINT])
def test_finalized_funding_checks_instruction_transfer_and_account(monkeypatch, configured_mint):
    program, mint, quest, user, intent, tx, account = fixture(configured_mint)
    result = run(monkeypatch, tx, account, program, mint, quest, user, intent)
    assert result[:4] == (
        123,
        0,
        1_250_000,
        "funded",
    )
    assert result[4:] == (
        datetime.fromtimestamp(1_700_000_000, timezone.utc),
        datetime.fromtimestamp(1_700_000_600, timezone.utc),
        datetime.fromtimestamp(1_700_000_900, timezone.utc),
        1_700_000_010,
    )


@pytest.mark.parametrize(
    "mutation",
    ["amount", "decimals", "mint", "destination", "signer", "quest_owner", "rules_hash", "failed", "pda"],
)
def test_mismatched_chain_data_rejected(monkeypatch, mutation):
    program, mint, quest, user, intent, tx, account = fixture()
    info = tx["meta"]["innerInstructions"][0]["instructions"][0]["parsed"]["info"]
    if mutation == "amount":
        info["tokenAmount"]["amount"] = "999"
    elif mutation == "decimals":
        info["tokenAmount"]["decimals"] = 9
    elif mutation == "mint":
        info["mint"] = str(Keypair().pubkey())
    elif mutation == "destination":
        info["destination"] = str(Keypair().pubkey())
    elif mutation == "signer":
        tx["transaction"]["message"]["accountKeys"][0]["signer"] = False
    elif mutation == "quest_owner":
        account["value"]["owner"] = str(Keypair().pubkey())
    elif mutation == "rules_hash":
        quest.rules_hash = "08" * 32
    elif mutation == "pda":
        tx["transaction"]["message"]["instructions"][0]["accounts"][2] = str(Keypair().pubkey())
    else:
        tx["meta"]["err"] = {"InstructionError": [0, "Custom"]}
    with pytest.raises(HTTPException) as exc:
        run(monkeypatch, tx, account, program, mint, quest, user, intent)
    assert exc.value.status_code == 422


def test_not_finalized_is_pending(monkeypatch):
    program, mint, quest, user, intent, _, account = fixture()
    assert run(monkeypatch, None, account, program, mint, quest, user, intent) is None


@pytest.mark.parametrize(
    ("action", "status"),
    [("select", 2), ("mark_refundable", 5), ("accept", 3), ("reject", 5)],
)
def test_finalized_quest_action_checks_signer_instruction_and_state(monkeypatch, action, status):
    program, mint, quest, user, _, tx, account = fixture()
    tx["transaction"]["message"]["accountKeys"] = [{"pubkey": user.wallet, "signer": True}]
    tx["transaction"]["message"]["instructions"] = [
        {
            "programId": program,
            "data": base58.b58encode(chain.ACTION_DISCRIMINATORS[action]).decode(),
            "accounts": (
                [chain.config_address(program), user.wallet, quest.onchain_address]
                if action in ("select", "mark_refundable")
                else [user.wallet, quest.onchain_address]
            ),
        }
    ]
    account["value"]["data"][0] = base64.b64encode(
        bytearray(account_blob := base64.b64decode(account["value"]["data"][0]))
    ).decode()
    account_raw = bytearray(account_blob)
    account_raw[286] = status
    account["value"]["data"][0] = base64.b64encode(account_raw).decode()

    async def fake_rpc(_url, method, _params):
        return tx if method == "getTransaction" else account

    monkeypatch.setattr(chain, "rpc", fake_rpc)
    assert asyncio.run(
        chain.verify_quest_action(
            "http://unused", program, mint, quest, user.wallet, action, "signature"
        )
    ) == (
        123,
        {
            "status": chain.ACTION_STATUSES[action],
            "verifier_wallet": quest.verifier_wallet,
            "evidence_hash": "00" * 32,
            "mint": mint,
            "total_funded": 1_250_000,
            "outstanding_liability": 1_250_000,
            "fee_bps": 250,
            "funding_deadline": datetime.fromtimestamp(1_700_000_000, timezone.utc),
            "selection_deadline": datetime.fromtimestamp(1_700_000_600, timezone.utc),
            "acceptance_deadline": datetime.fromtimestamp(1_700_000_900, timezone.utc),
            "completion_deadline": datetime.fromtimestamp(1_700_001_000, timezone.utc),
            "verification_deadline": datetime.fromtimestamp(1_700_001_600, timezone.utc),
            "accepted_at": datetime.fromtimestamp(1_700_000_000, timezone.utc),
        },
    )


def test_quest_action_rejects_wrong_signer(monkeypatch):
    program, mint, quest, user, _, tx, account = fixture()
    tx["transaction"]["message"]["accountKeys"] = [{"pubkey": user.wallet, "signer": False}]

    async def fake_rpc(_url, method, _params):
        return tx if method == "getTransaction" else account

    monkeypatch.setattr(chain, "rpc", fake_rpc)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            chain.verify_quest_action(
                "http://unused", program, mint, quest, user.wallet, "select", "signature"
            )
        )
    assert exc.value.status_code == 422


@pytest.mark.parametrize(("success", "status"), [(True, 4), (False, 5)])
def test_verification_requires_authorized_signer_instruction_hash_and_final_state(
    monkeypatch, success, status
):
    program, mint, quest, _, _, tx, account = fixture()
    evidence_hash = "cd" * 32
    verifier = quest.verifier_wallet
    tx["transaction"]["message"]["accountKeys"] = [{"pubkey": verifier, "signer": True}]
    tx["transaction"]["message"]["instructions"] = [
        {
            "programId": program,
            "data": base58.b58encode(
                chain.SUBMIT_VERIFICATION_DISCRIMINATOR
                + bytes.fromhex(evidence_hash)
                + bytes([int(success)])
            ).decode(),
            "accounts": [chain.config_address(program), verifier, quest.onchain_address],
        }
    ]
    raw = bytearray(base64.b64decode(account["value"]["data"][0]))
    raw[80:112] = base58.b58decode(verifier)
    raw[176:208] = bytes.fromhex(evidence_hash)
    raw[286] = status
    account["value"]["data"][0] = base64.b64encode(raw).decode()
    config_raw = bytearray(172)
    config_raw[:8] = hashlib.sha256(b"account:PlatformConfig").digest()[:8]
    config_raw[40:72] = base58.b58decode(verifier)
    config_raw[136:168] = base58.b58decode(mint)
    config_account = {
        "value": {
            "owner": program,
            "data": [base64.b64encode(config_raw).decode(), "base64"],
        }
    }

    async def fake_rpc(_url, method, params):
        if method == "getTransaction":
            return tx
        return config_account if params[0] == chain.config_address(program) else account

    monkeypatch.setattr(chain, "rpc", fake_rpc)
    result = asyncio.run(
        chain.verify_verification_action(
            "http://unused", program, mint, quest, verifier, evidence_hash, success, "signature"
        )
    )
    assert result[0] == 123
    assert result[1]["status"] == ("verified_success" if success else "refundable")
    assert result[1]["evidence_hash"] == evidence_hash


def test_verification_rejects_wrong_hash_and_non_verifier(monkeypatch):
    program, mint, quest, _, _, tx, account = fixture()
    tx["transaction"]["message"]["accountKeys"] = [
        {"pubkey": str(Keypair().pubkey()), "signer": True}
    ]

    async def fake_rpc(_url, method, _params):
        return tx if method == "getTransaction" else account

    monkeypatch.setattr(chain, "rpc", fake_rpc)
    with pytest.raises(HTTPException, match="did not sign"):
        asyncio.run(
            chain.verify_verification_action(
                "http://unused", program, mint, quest, quest.verifier_wallet, "cd" * 32, True, "sig"
            )
        )


def test_verification_expiry_needs_finalized_expire_instruction_and_refundable_state(monkeypatch):
    program, mint, quest, _, _, tx, account = fixture()
    tx["transaction"]["message"]["accountKeys"] = [
        {"pubkey": str(Keypair().pubkey()), "signer": True}
    ]
    tx["blockTime"] = 1_700_001_700
    tx["transaction"]["message"]["instructions"] = [
        {
            "programId": program,
            "data": base58.b58encode(chain.EXPIRE_QUEST_DISCRIMINATOR).decode(),
            "accounts": [quest.onchain_address],
        }
    ]
    raw = bytearray(base64.b64decode(account["value"]["data"][0]))
    raw[286] = 5
    account["value"]["data"][0] = base64.b64encode(raw).decode()

    async def fake_rpc(_url, method, _params):
        return tx if method == "getTransaction" else account

    monkeypatch.setattr(chain, "rpc", fake_rpc)
    result = asyncio.run(
        chain.verify_verification_expiry("http://unused", program, mint, quest, "signature")
    )
    assert result[0] == 123
    assert result[1]["status"] == "refundable"
