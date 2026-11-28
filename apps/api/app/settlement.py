"""Permissionless payout and signer-bound refund preparation/reconciliation."""

import asyncio
import base64
import hashlib
import struct
from collections import Counter
from collections.abc import Callable

import base58
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chain import (
    ATA_PROGRAM,
    TOKEN_PROGRAM,
    config_address,
    contribution_pda,
    get_finalized_quest_state,
    get_finalized_verifier_config,
    rpc,
    vault_address,
)
from app.config import Settings, reward_decimals
from app.models import Audit, ChainAction, Quest, Stream, User
from solders.pubkey import Pubkey


class SettlementRequest(BaseModel):
    action: str = Field(pattern=r"^(payout|refund)$")


class SettlementSignature(SettlementRequest):
    signature: str = Field(min_length=80, max_length=88)


def token_address(owner: str, mint: str) -> str:
    return str(
        Pubkey.find_program_address(
            [
                bytes(Pubkey.from_string(owner)),
                bytes(Pubkey.from_string(TOKEN_PROGRAM)),
                bytes(Pubkey.from_string(mint)),
            ],
            ATA_PROGRAM,
        )[0]
    )


async def refund_amount(
    settings: Settings, quest: Quest, wallet: str, *, require_unclaimed: bool
) -> int:
    result = await rpc(
        settings.solana_rpc_url,
        "getAccountInfo",
        [
            contribution_pda(quest.onchain_address, wallet, settings.program_id),
            {"encoding": "base64", "commitment": "finalized"},
        ],
    )
    value = result.get("value") if result else None
    if not value or value.get("owner") != settings.program_id:
        raise HTTPException(409, "No on-chain contribution for this wallet")
    try:
        raw = base64.b64decode(value["data"][0], validate=True)
        valid = (
            len(raw) >= 82
            and raw[:8] == hashlib.sha256(b"account:Contribution").digest()[:8]
            and raw[8:40] == bytes(Pubkey.from_string(quest.onchain_address))
            and raw[40:72] == bytes(Pubkey.from_string(wallet))
        )
        amount = struct.unpack_from("<Q", raw, 72)[0] if valid else 0
    except (ValueError, KeyError, TypeError):
        amount = 0
    if not amount:
        raise HTTPException(422, "Invalid on-chain contribution")
    if bool(raw[80]) == require_unclaimed:
        raise HTTPException(409, "Contribution refund state does not match action")
    return amount


async def settlement_plan(
    settings: Settings, quest: Quest, wallet: str, action: str, *, preparing: bool
) -> tuple[dict, list[tuple[str, bool, bool]], list[tuple[str, int]], bytes, int]:
    state = await get_finalized_quest_state(
        settings.solana_rpc_url, settings.program_id, settings.reward_mint, quest
    )
    mint = settings.reward_mint
    vault = vault_address(quest.onchain_address, mint)
    if action == "payout":
        if state["status"] != ("verified_success" if preparing else "paid"):
            raise HTTPException(409, "Quest is not eligible for this payout step")
        config = await get_finalized_verifier_config(
            settings.solana_rpc_url, settings.program_id, mint
        )
        total = state["total_funded"]
        fee = total * state["fee_bps"] // 10_000
        if not total or (preparing and state["outstanding_liability"] != total):
            raise HTTPException(422, "Quest payout liability is invalid")
        if not preparing and state["outstanding_liability"] != 0:
            raise HTTPException(422, "Paid quest retains a liability")
        recipients = [(token_address(quest.streamer_wallet, mint), total - fee)]
        if fee:
            recipients.append((token_address(config["fee_recipient"], mint), fee))
        keys = [
            (config_address(settings.program_id), False, False),
            (mint, False, False),
            (quest.onchain_address, False, True),
            (vault, False, True),
            (token_address(quest.streamer_wallet, mint), False, True),
            (token_address(config["fee_recipient"], mint), False, True),
            (TOKEN_PROGRAM, False, False),
        ]
        name = "settle_success"
        amount = total
    else:
        if state["status"] not in (("refundable",) if preparing else ("refundable", "refunded")):
            raise HTTPException(409, "Quest is not eligible for this refund step")
        amount = await refund_amount(settings, quest, wallet, require_unclaimed=preparing)
        recipient = token_address(wallet, mint)
        recipients = [(recipient, amount)]
        keys = [
            (wallet, True, False),
            (mint, False, False),
            (quest.onchain_address, False, True),
            (contribution_pda(quest.onchain_address, wallet, settings.program_id), False, True),
            (recipient, False, True),
            (vault, False, True),
            (TOKEN_PROGRAM, False, False),
        ]
        name = "claim_refund"
    return state, keys, recipients, hashlib.sha256(f"global:{name}".encode()).digest()[:8], amount


async def verify_settlement(
    settings: Settings, quest: Quest, wallet: str, body: SettlementSignature
) -> tuple[int, dict, int] | None:
    tx = await rpc(
        settings.solana_rpc_url,
        "getTransaction",
        [
            body.signature,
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
        raise HTTPException(422, "Settlement transaction failed")
    state, keys, recipients, discriminator, amount = await settlement_plan(
        settings, quest, wallet, body.action, preparing=False
    )
    message = tx["transaction"]["message"]
    if body.action == "refund" and not any(
        key.get("pubkey") == wallet and key.get("signer")
        for key in message.get("accountKeys", [])
        if isinstance(key, dict)
    ):
        raise HTTPException(422, "Contributor did not sign the refund")
    expected = Counter(recipients)
    matched = False
    for index, instruction in enumerate(message.get("instructions", [])):
        if instruction.get("programId") != settings.program_id:
            continue
        try:
            data = base58.b58decode(instruction["data"])
        except (KeyError, ValueError):
            continue
        if data != discriminator or instruction.get("accounts") != [key[0] for key in keys]:
            continue
        actual = Counter()
        for group in tx["meta"].get("innerInstructions", []):
            if group.get("index") != index:
                continue
            for ix in group.get("instructions", []):
                if (
                    ix.get("programId") != TOKEN_PROGRAM
                    or ix.get("parsed", {}).get("type") != "transferChecked"
                ):
                    continue
                info = ix["parsed"]["info"]
                if (
                    info.get("source") != vault_address(quest.onchain_address, settings.reward_mint)
                    or info.get("authority") != quest.onchain_address
                    or info.get("mint") != settings.reward_mint
                    or info.get("tokenAmount", {}).get("decimals")
                    != reward_decimals(settings.reward_mint)
                ):
                    raise HTTPException(
                        422, "Settlement transfer source, authority or mint mismatch"
                    )
                actual[(info.get("destination"), int(info["tokenAmount"]["amount"]))] += 1
        if actual == expected:
            matched = True
            break
    if not matched:
        raise HTTPException(422, "Exact settlement instruction and transfers not found")
    return tx["slot"], state, amount


def register_settlement_routes(
    app: FastAPI, settings: Settings, db: Callable, user: Callable, add_event: Callable
) -> None:
    @app.post("/api/v1/quests/{quest_id}/settlement/prepare")
    async def prepare(
        quest_id: str,
        body: SettlementRequest,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        quest = session.get(Quest, quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        _state, keys, _recipients, data, amount = await settlement_plan(
            settings, quest, actor.wallet, body.action, preparing=True
        )
        return {
            "data": {
                "program_id": settings.program_id,
                "mint": settings.reward_mint,
                "token_accounts": [
                    {"owner": owner, "address": token_address(owner, settings.reward_mint)}
                    for owner in (
                        [
                            quest.streamer_wallet,
                            (
                                await get_finalized_verifier_config(
                                    settings.solana_rpc_url,
                                    settings.program_id,
                                    settings.reward_mint,
                                )
                            )["fee_recipient"],
                        ]
                        if body.action == "payout"
                        else [actor.wallet]
                    )
                ],
                "action": body.action,
                "amount_base_units": str(amount),
                "instruction": {
                    "accounts": [
                        {"pubkey": key, "is_signer": signer, "is_writable": writable}
                        for key, signer, writable in keys
                    ],
                    "data_base64": base64.b64encode(data).decode(),
                },
            }
        }

    @app.post("/api/v1/quests/{quest_id}/settlement/reconcile")
    def reconcile(
        quest_id: str,
        body: SettlementSignature,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        quest = session.scalar(select(Quest).where(Quest.id == quest_id).with_for_update())
        if quest is None:
            raise HTTPException(404, "Quest not found")
        prior = session.scalar(select(ChainAction).where(ChainAction.signature == body.signature))
        if prior:
            if (
                prior.quest_id != quest.id
                or prior.action != body.action
                or (body.action == "refund" and prior.user_id != actor.id)
            ):
                raise HTTPException(409, "Signature already belongs to a different action")
            return {
                "data": {
                    "status": "finalized",
                    "signature": body.signature,
                    "quest_status": quest.status,
                    "slot": prior.slot,
                }
            }
        result = asyncio.run(verify_settlement(settings, quest, actor.wallet, body))
        if result is None:
            return {"data": {"status": "pending", "signature": body.signature}}
        slot, state, amount = result
        quest.status = state["status"]
        session.add(
            ChainAction(
                quest_id=quest.id,
                user_id=actor.id,
                action=body.action,
                signature=body.signature,
                slot=slot,
            )
        )
        session.add(
            Audit(
                actor_id=actor.id,
                action=f"settlement.{body.action}",
                detail={
                    "signature": body.signature,
                    "slot": slot,
                    "amount_base_units": str(amount),
                },
            )
        )
        stream = session.scalar(
            select(Stream).where(Stream.id == quest.stream_id).with_for_update()
        )
        add_event(
            session,
            stream,
            "quest.settlement_finalized",
            {
                "quest_id": quest.id,
                "action": body.action,
                "signature": body.signature,
                "amount_base_units": str(amount),
                "status": quest.status,
            },
            quest.id,
        )
        session.commit()
        return {
            "data": {
                "status": "finalized",
                "signature": body.signature,
                "quest_status": quest.status,
                "slot": slot,
                "amount_base_units": str(amount),
            }
        }
