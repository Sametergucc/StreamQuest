import asyncio
import base58
from datetime import timedelta
from threading import Lock
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from nacl.signing import SigningKey
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import User, utcnow
from test_api_postgres import client as postgres_client, login

client = postgres_client


@pytest.mark.parametrize(
    ("domain", "cluster"), [("other.example", "localnet"), ("localhost", "devnet")]
)
def test_login_cannot_consume_nonce_from_another_api_scope(client, domain, cluster):
    from app.auth import create_challenge

    api, engine = client
    key = SigningKey.generate()
    wallet = base58.b58encode(bytes(key.verify_key)).decode()
    with Session(engine) as db:
        message, _expiry = create_challenge(db, wallet, cluster, domain)
    signature = base58.b58encode(key.sign(message.encode()).signature).decode()
    assert (
        api.post(
            "/api/v1/auth/verify",
            json={"wallet": wallet, "message": message, "signature": signature},
        ).status_code
        == 401
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"solana_cluster": "mainnet-beta"},
        {"solana_rpc_url": "https://api.mainnet-beta.solana.com"},
        {"solana_cluster": "devnet", "solana_rpc_url": "http://remote.example"},
        {
            "solana_cluster": "devnet",
            "solana_rpc_url": "https://api.devnet.solana.com",
            "local_streamer_signup": True,
        },
        {"reward_mint": "not-a-public-key"},
        {"max_evidence_image_bytes": 20 * 1024 * 1024},
        {"web_origin": "*"},
        {"web_origin": "https://streamquest.example", "cookie_secure": False},
    ],
)
def test_release_config_fails_closed(overrides):
    defaults = {
        "database_url": "postgresql+psycopg://test@127.0.0.1/test",
        "reward_mint": "11111111111111111111111111111111",
    }
    with pytest.raises(ValidationError):
        Settings(**(defaults | overrides))


def test_devnet_startup_rejects_wrong_genesis(monkeypatch):
    import app.main as main

    async def wrong_network(*_args):
        return "mainnet-genesis-is-not-devnet"

    monkeypatch.setattr(main, "rpc", wrong_network)
    settings = Settings(
        database_url="postgresql+psycopg://test@127.0.0.1/test",
        reward_mint="11111111111111111111111111111111",
        solana_cluster="devnet",
        solana_rpc_url="https://api.devnet.solana.com",
    )
    with (
        pytest.raises(RuntimeError, match="not Solana Devnet"),
        TestClient(main.create_app(settings)),
    ):
        pass


def test_concurrent_funding_snapshots_cannot_overwrite_newer_total(client, monkeypatch):
    api, engine = client
    login(api, SigningKey.generate())
    with Session(engine) as db:
        db.scalar(select(User)).role = "streamer"
        db.commit()
    stream_id = api.post("/api/v1/streams", json={"title": "Release concurrency fixture"}).json()[
        "data"
    ]["id"]
    quest_id = api.post(
        "/api/v1/quests",
        json={
            "stream_id": stream_id,
            "quest_id": 777,
            "title": "Win race",
            "rules_hash": "07" * 32,
        },
    ).json()["data"]["id"]
    intents = [
        api.post(
            "/api/v1/blockchain/transactions/prepare",
            json={"quest_id": quest_id, "amount": 1000000},
        ).json()["data"]["intent_id"]
        for _ in range(2)
    ]
    counter = 0
    guard = Lock()

    async def snapshots(*_args):
        nonlocal counter
        with guard:
            counter += 1
            number = counter
        # Explicit synthetic RPC snapshots: the older snapshot completes last without the row lock.
        await asyncio.sleep(0.15 if number == 1 else 0.01)
        now = utcnow()
        return (
            number,
            0,
            number * 1000000,
            "funded",
            now - timedelta(seconds=1),
            now + timedelta(minutes=10),
            now + timedelta(minutes=15),
            int(now.timestamp()),
        )

    import app.main as main

    monkeypatch.setattr(main, "verify_funding", snapshots)
    bodies = [
        {"intent_id": intent, "signature": str(index + 1) * 88}
        for index, intent in enumerate(intents)
    ]
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(
                lambda body: api.post("/api/v1/blockchain/transactions/reconcile", json=body),
                bodies,
            )
        )
    assert all(response.status_code == 200 for response in responses)
    assert api.get(f"/api/v1/quests/{quest_id}").json()["data"]["total_base_units"] == "2000000"
