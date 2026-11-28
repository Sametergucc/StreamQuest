"""Explicit synthetic-RPC negative coverage; real acceptance is tests/phase6.ts."""

import asyncio
from copy import deepcopy
from types import SimpleNamespace

import base58
import pytest
from fastapi import HTTPException
from solders.keypair import Keypair

from app import settlement
from app.config import NATIVE_SOL_MINT, reward_decimals


def fixture(use_native_sol=False):
    wallet, program, mint, quest_address, recipient = [str(Keypair().pubkey()) for _ in range(5)]
    if use_native_sol:
        mint = NATIVE_SOL_MINT
    settings = SimpleNamespace(solana_rpc_url="http://unused", program_id=program, reward_mint=mint)
    quest = SimpleNamespace(onchain_address=quest_address)
    keys = [(wallet, True, False), (quest_address, False, True)]
    data = b"12345678"
    info = {
        "source": settlement.vault_address(quest_address, mint),
        "destination": recipient,
        "authority": quest_address,
        "mint": mint,
        "tokenAmount": {"amount": "1000000", "decimals": reward_decimals(mint)},
    }
    tx = {
        "slot": 123,
        "meta": {
            "err": None,
            "innerInstructions": [
                {
                    "index": 0,
                    "instructions": [
                        {
                            "programId": settlement.TOKEN_PROGRAM,
                            "parsed": {"type": "transferChecked", "info": info},
                        }
                    ],
                }
            ],
        },
        "transaction": {
            "message": {
                "accountKeys": [{"pubkey": wallet, "signer": True}],
                "instructions": [
                    {
                        "programId": program,
                        "data": base58.b58encode(data).decode(),
                        "accounts": [wallet, quest_address],
                    }
                ],
            }
        },
    }
    return settings, quest, wallet, keys, data, recipient, tx


@pytest.mark.parametrize(
    "mutation",
    [
        None,
        "recipient",
        "amount",
        "mint",
        "source",
        "authority",
        "decimals",
        "signer",
        "instruction",
        "accounts",
        "failed",
        "duplicate_transfer",
    ],
)
@pytest.mark.parametrize("use_native_sol", [False, True])
def test_exact_refund_instruction_and_transfer_required(monkeypatch, mutation, use_native_sol):
    settings, quest, wallet, keys, data, recipient, tx = fixture(use_native_sol)
    info = tx["meta"]["innerInstructions"][0]["instructions"][0]["parsed"]["info"]
    if mutation in ("mint", "source", "authority"):
        info[mutation] = str(Keypair().pubkey())
    elif mutation == "recipient":
        info["destination"] = str(Keypair().pubkey())
    elif mutation == "amount":
        info["tokenAmount"]["amount"] = "999999"
    elif mutation == "decimals":
        info["tokenAmount"]["decimals"] = 6 if use_native_sol else 9
    elif mutation == "signer":
        tx["transaction"]["message"]["accountKeys"][0]["signer"] = False
    elif mutation == "instruction":
        tx["transaction"]["message"]["instructions"][0]["data"] = base58.b58encode(
            b"wrong"
        ).decode()
    elif mutation == "accounts":
        tx["transaction"]["message"]["instructions"][0]["accounts"].reverse()
    elif mutation == "failed":
        tx["meta"]["err"] = {"InstructionError": [0, "Custom"]}
    elif mutation == "duplicate_transfer":
        tx["meta"]["innerInstructions"][0]["instructions"] *= 2

    async def rpc(*_args):
        return deepcopy(tx)

    async def plan(*_args, **_kwargs):
        return {"status": "refunded"}, keys, [(recipient, 1000000)], data, 1000000

    monkeypatch.setattr(settlement, "rpc", rpc)
    monkeypatch.setattr(settlement, "settlement_plan", plan)
    body = settlement.SettlementSignature(action="refund", signature="1" * 88)
    if mutation is None:
        assert asyncio.run(settlement.verify_settlement(settings, quest, wallet, body))[0] == 123
    else:
        with pytest.raises(HTTPException):
            asyncio.run(settlement.verify_settlement(settings, quest, wallet, body))


def test_unavailable_finalized_transaction_remains_pending(monkeypatch):
    async def rpc(*_args):
        return None

    monkeypatch.setattr(settlement, "rpc", rpc)
    settings = SimpleNamespace(solana_rpc_url="http://unused")
    body = settlement.SettlementSignature(action="payout", signature="1" * 88)
    assert asyncio.run(settlement.verify_settlement(settings, None, "wallet", body)) is None
