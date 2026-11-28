import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import base58
import pytest
from fastapi.testclient import TestClient
from nacl.signing import SigningKey
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app.config import NATIVE_SOL_MINT, Settings
from app.main import create_app
from app.models import Nonce, Quest, Stream, User, Vote, VotingRound, utcnow


@pytest.fixture
def client(request):
    url = os.getenv("STREAMQUEST_DATABASE_URL")
    if not url:
        pytest.skip("PostgreSQL integration database not configured")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE audit_logs, contributions, funding_intents, quests, streams, login_sessions, auth_nonces, users CASCADE"
            )
        )
    settings = Settings(
        database_url=url,
        reward_mint=os.environ["STREAMQUEST_REWARD_MINT"],
        local_streamer_signup=getattr(request, "param", False),
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client, engine
    engine.dispose()


def login(client, key):
    wallet = base58.b58encode(bytes(key.verify_key)).decode()
    challenge = client.post(
        "/api/v1/auth/challenge", json={"wallet": wallet, "cluster": "localnet"}
    )
    assert challenge.status_code == 200
    message = challenge.json()["data"]["message"]
    signature = base58.b58encode(key.sign(message.encode()).signature).decode()
    verified = client.post(
        "/api/v1/auth/verify", json={"wallet": wallet, "message": message, "signature": signature}
    )
    assert verified.status_code == 200
    return wallet, message, signature


def test_nonce_replay_wrong_signer_and_role(client):
    api, engine = client
    assert api.get("/api/v1/blockchain/config").json()["data"]["cluster"] == "localnet"
    key = SigningKey.generate()
    wallet, message, signature = login(api, key)
    assert api.get("/api/v1/auth/me").json()["data"]["wallet"] == wallet
    assert (
        api.post(
            "/api/v1/auth/verify",
            json={"wallet": wallet, "message": message, "signature": signature},
        ).status_code
        == 401
    )
    assert api.post("/api/v1/streams", json={"title": "Race room"}).status_code == 403
    challenge = api.post(
        "/api/v1/auth/challenge", json={"wallet": wallet, "cluster": "localnet"}
    ).json()["data"]["message"]
    wrong_signature = base58.b58encode(
        SigningKey.generate().sign(challenge.encode()).signature
    ).decode()
    assert (
        api.post(
            "/api/v1/auth/verify",
            json={"wallet": wallet, "message": challenge, "signature": wrong_signature},
        ).status_code
        == 401
    )
    with Session(engine) as db:
        db.scalar(select(Nonce).where(Nonce.challenge == challenge)).expires_at = utcnow()
        db.commit()
    correct_signature = base58.b58encode(key.sign(challenge.encode()).signature).decode()
    assert (
        api.post(
            "/api/v1/auth/verify",
            json={"wallet": wallet, "message": challenge, "signature": correct_signature},
        ).status_code
        == 401
    )
    with Session(engine) as db:
        row = db.scalar(select(User).where(User.wallet == wallet))
        row.role = "streamer"
        db.commit()
    assert api.post("/api/v1/streams", json={"title": "Race room"}).status_code == 200
    api.post("/api/v1/auth/logout")
    assert api.get("/api/v1/auth/me").status_code == 401


def test_game_broadcast_directory_and_owner_controls(client):
    api, engine = client
    endpoint = "/api/v1/streams"
    body = {"title": "Broadcast test fixture", "game_slug": "gta6", "broadcast_url": "https://www.twitch.tv/Example_Channel"}
    assert api.post(endpoint, json=body).status_code == 401
    assert api.get(endpoint, params={"game_slug": "unsupported"}).status_code == 422

    owner = SigningKey.generate()
    owner_wallet, *_ = login(api, owner)
    assert api.post(endpoint, json=body).status_code == 403
    denied = api.post(endpoint, json={**body, "activate_streamer": True})
    assert denied.status_code == 403
    assert denied.json()["detail"].startswith("This wallet needs streamer access.")
    assert api.get("/api/v1/auth/me").json()["data"]["role"] == "viewer"
    with Session(engine) as db:
        db.scalar(select(User).where(User.wallet == owner_wallet)).role = "streamer"
        db.commit()
    draft = api.post(endpoint, json={"title": "Legacy draft"}).json()["data"]
    assert draft["game_slug"] == "gta5"
    assert draft["video_id"] is None

    for invalid in (
        "http://www.twitch.tv/example_channel",
        "https://www.twitch.tv.invalid/example_channel",
        "https://www.twitch.tv@example.com/example_channel",
        "https://www.twitch.tv/videos/123456",
        "https://youtu.be/invalid",
        "https://www.youtube.com/watch?v=abcdefghijk&v=12345678901",
    ):
        assert api.post(endpoint, json={**body, "broadcast_url": invalid}).status_code == 422
    assert api.post(endpoint, json={**body, "title": "   "}).status_code == 422

    response = api.post(endpoint, json=body)
    assert response.status_code == 200
    room = response.json()["data"]
    assert room["status"] == "live"
    assert room["video_provider"] == "twitch"
    assert room["video_id"] == "example_channel"
    assert api.post(endpoint, json=body).status_code == 409
    race_room = api.post(endpoint, json={
        **body, "game_slug": "gta5", "broadcast_url": "https://www.youtube.com/live/abcdefghijk?si=ignored",
    }).json()["data"]
    assert race_room["video_provider"] == "youtube"
    assert race_room["video_id"] == "abcdefghijk"

    api.post("/api/v1/auth/logout")
    assert api.get(f'{endpoint}/{room["id"]}').json()["data"] == room
    assert api.get(endpoint, params={"game_slug": "gta6", "limit": 1}).json()["data"] == {
        "rooms": [room], "has_more": False,
    }
    assert api.get(endpoint, params={"game_slug": "gta5"}).json()["data"]["rooms"] == [race_room]
    assert api.get(endpoint, params={"game_slug": "gta6", "offset": 1}).json()["data"]["rooms"] == []
    close_endpoint = f'{endpoint}/{room["id"]}/end'
    assert api.post(close_endpoint).status_code == 401
    login(api, SigningKey.generate())
    assert api.post(close_endpoint).status_code == 403
    quest = {"stream_id": room["id"], "quest_id": 42, "title": "Win race", "rules_hash": "07" * 32}
    assert api.post("/api/v1/quests", json=quest).status_code == 422
    assert api.post("/api/v1/quests", json={**quest, "stream_id": race_room["id"]}).status_code == 200
    login(api, owner)
    assert api.post("/api/v1/quests", json={**quest, "stream_id": race_room["id"], "quest_id": 43}).status_code == 403
    assert api.post(close_endpoint).json()["data"]["status"] == "ended"
    assert api.post(close_endpoint).json()["data"]["status"] == "ended"
    assert api.get(endpoint, params={"game_slug": "gta6"}).json()["data"]["rooms"] == []
    assert api.post(endpoint, json=body).status_code == 200


@pytest.mark.parametrize("client", [True], indirect=True)
def test_local_viewer_can_activate_streaming_through_a_valid_first_room(client):
    api, _engine = client
    endpoint = "/api/v1/streams"
    body = {
        "title": "Local streamer onboarding fixture",
        "game_slug": "gta6",
        "broadcast_url": "https://www.twitch.tv/example_channel",
        "activate_streamer": True,
    }
    assert api.post(endpoint, json=body).status_code == 401
    wallet, *_ = login(api, SigningKey.generate())
    assert api.post(endpoint, json={**body, "broadcast_url": None}).status_code == 403
    assert api.post(endpoint, json={**body, "broadcast_url": "https://example.org/video"}).status_code == 422
    assert api.get("/api/v1/auth/me").json()["data"]["role"] == "viewer"

    response = api.post(endpoint, json=body)
    assert response.status_code == 200
    room = response.json()["data"]
    assert room["streamer_wallet"] == wallet
    assert api.get("/api/v1/auth/me").json()["data"]["role"] == "streamer"
    assert api.post(endpoint, json=body).status_code == 409
    assert api.post(f'{endpoint}/{room["id"]}/end').json()["data"]["status"] == "ended"


@pytest.mark.parametrize("decision", ["accepted", "declined"])
def test_broadcast_community_proposals_votes_and_pick(client, decision):
    api, engine = client
    owner = SigningKey.generate()
    login(api, owner)
    with Session(engine) as db:
        db.scalar(select(User)).role = "streamer"
        db.commit()
    for slug in ("gta6", "cs2", "gta5"):
        created = api.post("/api/v1/streams", json={
            "title": f"QA {slug}", "game_slug": slug,
            "broadcast_url": "https://www.twitch.tv/example_channel",
        })
        assert created.status_code == 200
        if slug == "gta6":
            base = f'/api/v1/streams/{created.json()["data"]["id"]}/community-challenges'
        elif slug == "cs2":
            other = f'/api/v1/streams/{created.json()["data"]["id"]}/community-challenges'
        else:
            race = f'/api/v1/streams/{created.json()["data"]["id"]}/community-challenges'
    assert api.get(race).status_code == 409
    assert api.post(f"{base}/finish").status_code == 409
    first = {"id": str(uuid4()), "title": "Try a scenic route", "suggested_amount_base_units": "2500001"}
    first["rules"] = " Stay on the marked road. "
    second = {"id": str(uuid4()), "title": "Find a collectible"}
    decision_body = {"challenge_id": second["id"], "decision": decision}
    assert api.post(base, json=first).status_code == 403
    assert api.post(f"{base}/vote", json={"challenge_id": first["id"]}).status_code == 403
    api.post("/api/v1/auth/logout")
    assert api.get(base).json()["data"]["proposals"] == []
    assert api.post(base, json=first).status_code == 401
    viewer = SigningKey.generate()
    wallet, *_ = login(api, viewer)
    assert api.post(base, json={**first, "suggested_amount_base_units": "9223372036854775808"}).status_code == 422
    posted = api.post(base, json=first)
    assert posted.status_code == 200
    assert posted.json()["data"]["proposals"][0]["suggested_amount_base_units"] == "2500001"
    assert posted.json()["data"]["proposals"][0]["rules"] == "Stay on the marked road."
    assert posted.json()["data"]["proposals"][0]["suggested_reward_asset"] == "SQUSD"
    assert api.post(base, json={
        **first, "id": str(uuid4()), "suggested_reward_asset": "SOL",
    }).status_code == 409
    assert len(api.post(base, json=first).json()["data"]["proposals"]) == 1
    assert api.post(base, json={**first, "title": "Changed retry"}).status_code == 409
    assert api.post(base, json={**first, "rules": "Different rule"}).status_code == 409
    assert api.post(base, json=second).status_code == 200
    assert api.post(f"{other}/vote", json={"challenge_id": first["id"]}).status_code == 404
    assert api.post(f"{base}/finish").status_code == 403
    assert api.post(f"{base}/decision", json=decision_body).status_code == 403
    first_vote = api.post(f"{base}/vote", json={"challenge_id": first["id"]}).json()["data"]
    assert first_vote["my_wallet"] == wallet
    assert first_vote["my_vote"] == first["id"]
    changed = api.post(f"{base}/vote", json={"challenge_id": second["id"]}).json()["data"]
    assert changed["my_vote"] == second["id"]
    assert [(item["id"], item["vote_count"]) for item in changed["proposals"]] == [
        (second["id"], 1), (first["id"], 0),
    ]
    login(api, owner)
    assert api.post(f"{base}/decision", json=decision_body).status_code == 409
    finished = api.post(f"{base}/finish").json()["data"]
    assert finished["selected_id"] == second["id"] and finished["accepting"] is False
    assert finished["decision"] is None
    assert api.post(f"{base}/finish").json()["data"]["selected_id"] == second["id"]
    assert api.post(f"{base}/vote", json={"challenge_id": first["id"]}).status_code == 403
    assert api.post(f"{base}/decision", json={**decision_body, "challenge_id": first["id"]}).status_code == 409
    decided = api.post(f"{base}/decision", json=decision_body)
    assert decided.status_code == 200
    assert decided.json()["data"]["decision"] == decision
    assert api.post(f"{base}/decision", json=decision_body).json()["data"]["decision"] == decision
    other_decision = "declined" if decision == "accepted" else "accepted"
    assert api.post(f"{base}/decision", json={**decision_body, "decision": other_decision}).status_code == 409
    login(api, viewer)
    assert api.post(f"{base}/vote", json={"challenge_id": first["id"]}).status_code == 409
    api.post("/api/v1/auth/logout")
    public = api.get(base).json()["data"]
    assert public["my_vote"] is None and public["my_wallet"] is None
    assert public["selected_id"] == second["id"]
    assert public["decision"] == decision
    assert public["proposals"][0]["rules"] is None


def test_finalized_reconciliation_is_idempotent(client, monkeypatch):
    api, engine = client
    streamer_key = SigningKey.generate()
    login(api, streamer_key)
    with Session(engine) as db:
        db.scalar(select(User)).role = "streamer"
        db.commit()
    stream_id = api.post("/api/v1/streams", json={"title": "Race room"}).json()["data"]["id"]
    api.post("/api/v1/auth/logout")
    login(api, SigningKey.generate())
    quest = api.post(
        "/api/v1/quests",
        json={"stream_id": stream_id, "quest_id": 42, "title": "Win race", "rules_hash": "07" * 32},
    )
    assert quest.status_code == 200
    quest_id = quest.json()["data"]["id"]
    prepared = api.post(
        "/api/v1/blockchain/transactions/prepare", json={"quest_id": quest_id, "amount": 1250000}
    )
    assert prepared.status_code == 200
    assert prepared.json()["data"]["amount_base_units"] == "1250000"
    intent_id = prepared.json()["data"]["intent_id"]

    async def pending(*_args):
        return None

    import app.main as main

    monkeypatch.setattr(main, "verify_funding", pending)
    body = {"intent_id": intent_id, "signature": "1" * 88}
    assert (
        api.post("/api/v1/blockchain/transactions/reconcile", json=body).json()["data"]["status"]
        == "pending"
    )

    async def finalized(*_args):
        now = utcnow()
        return (
            123,
            0,
            1250000,
            "funded",
            now - timedelta(seconds=1),
            now + timedelta(minutes=10),
            now + timedelta(minutes=15),
            int(now.timestamp()),
        )

    monkeypatch.setattr(main, "verify_funding", finalized)
    response = api.post("/api/v1/blockchain/transactions/reconcile", json=body)
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "finalized"
    assert api.post("/api/v1/blockchain/transactions/reconcile", json=body).status_code == 200
    assert (
        api.post(
            "/api/v1/blockchain/transactions/reconcile", json={**body, "signature": "2" * 88}
        ).status_code
        == 409
    )
    assert api.get(f"/api/v1/quests/{quest_id}").json()["data"]["total_base_units"] == "1250000"
    with engine.connect() as connection:
        assert connection.execute(text("select count(*) from contributions")).scalar() == 1


def seed_round(engine, quest_amounts=(1000, 1000), vote_count=1):
    streamer_key = SigningKey.generate()
    streamer_wallet = base58.b58encode(bytes(streamer_key.verify_key)).decode()
    viewer_keys = [SigningKey.generate() for _ in range(vote_count)]
    viewer_wallets = [base58.b58encode(bytes(key.verify_key)).decode() for key in viewer_keys]
    with Session(engine) as db:
        streamer = User(wallet=streamer_wallet, role="streamer")
        viewers = [User(wallet=wallet, role="viewer") for wallet in viewer_wallets]
        db.add_all([streamer, *viewers])
        db.flush()
        stream = Stream(streamer_id=streamer.id, title="Community room", status="live")
        db.add(stream)
        db.flush()
        now = utcnow()
        quests = []
        for index, amount in enumerate(quest_amounts):
            creator_wallet = base58.b58encode(bytes(SigningKey.generate().verify_key)).decode()
            onchain_address = base58.b58encode(bytes(SigningKey.generate().verify_key)).decode()
            quest = Quest(
                stream_id=stream.id,
                creator_id=viewers[0].id,
                creator_wallet=creator_wallet,
                streamer_wallet=streamer_wallet,
                quest_id=index,
                onchain_address=onchain_address,
                rules_hash=f"{index + 1:02x}" * 32,
                title=f"Race challenge {index + 1}",
                status="funded",
                total_base_units=amount,
                first_funded_at=now - timedelta(minutes=10 - index),
                first_funding_slot=100 + index,
                funding_deadline=now - timedelta(seconds=5),
                selection_deadline=now + timedelta(minutes=10),
                acceptance_deadline=now + timedelta(minutes=15),
            )
            quests.append(quest)
        db.add_all(quests)
        db.commit()
        return stream.id, [quest.id for quest in quests], viewer_keys, streamer_wallet, streamer_key


def expire_round(engine, round_id):
    with Session(engine) as db:
        row = db.get(VotingRound, round_id)
        row.ends_at = utcnow() - timedelta(seconds=1)
        db.commit()


def test_sol_startup_rejects_database_with_legacy_quests(client, monkeypatch):
    _, engine = client
    seed_round(engine)
    from app import main

    async def finalized_sol_config(_url, _program_id, mint):
        assert mint == NATIVE_SOL_MINT
        return {"reward_mint": mint}

    monkeypatch.setattr(main, "get_finalized_verifier_config", finalized_sol_config)
    settings = Settings(
        database_url=os.environ["STREAMQUEST_DATABASE_URL"], reward_mint=NATIVE_SOL_MINT
    )
    with pytest.raises(RuntimeError, match="separate database"):
        with TestClient(create_app(settings)):
            pass


def test_vote_change_deadline_and_close_result_are_atomic(client):
    api, engine = client
    stream_id, quest_ids, viewer_keys, _, streamer_key = seed_round(engine)
    login(api, viewer_keys[0])
    assert api.post(f"/api/v1/streams/{stream_id}/voting-round/start").status_code == 403
    streamer_client = TestClient(api.app)
    login(streamer_client, streamer_key)
    response = streamer_client.post(f"/api/v1/streams/{stream_id}/voting-round/start")
    assert response.status_code == 200
    round_data = response.json()["data"]
    round_id = round_data["id"]
    assert round_data["status"] == "open"
    assert len(round_data["quests"]) == 2
    assert (
        api.post(
            f"/api/v1/voting-rounds/{round_id}/vote", json={"quest_id": quest_ids[0]}
        ).status_code
        == 200
    )
    changed = api.post(f"/api/v1/voting-rounds/{round_id}/vote", json={"quest_id": quest_ids[1]})
    assert changed.status_code == 200
    counts = {quest["id"]: quest["vote_count"] for quest in changed.json()["data"]["quests"]}
    assert counts == {quest_ids[0]: 0, quest_ids[1]: 1}
    with Session(engine) as db:
        assert db.scalar(select(func.count(Vote.id)).where(Vote.voting_round_id == round_id)) == 1
    assert api.post(f"/api/v1/voting-rounds/{round_id}/close").status_code == 409
    expire_round(engine, round_id)
    assert (
        api.post(
            f"/api/v1/voting-rounds/{round_id}/vote", json={"quest_id": quest_ids[0]}
        ).status_code
        == 409
    )
    closed = api.post(f"/api/v1/voting-rounds/{round_id}/close")
    assert closed.status_code == 200
    result = closed.json()["data"]
    assert result["winning_quest_id"] == quest_ids[1]
    again = api.post(f"/api/v1/voting-rounds/{round_id}/close")
    assert again.json()["data"]["winning_quest_id"] == quest_ids[1]
    with Session(engine) as db:
        loser = db.get(Quest, quest_ids[0])
        winner = db.get(Quest, quest_ids[1])
        assert loser.status == "funded"  # Database intent never impersonates an on-chain refund.
        assert loser.refund_transition_pending is True
        assert winner.status == "funded"  # Selection waits for the coordinator's real signature.


def test_vote_tie_break_uses_funding_time_and_concurrent_close_is_idempotent(client):
    api, engine = client
    stream_id, quest_ids, viewer_keys, _, streamer_key = seed_round(engine, vote_count=2)
    streamer_client = TestClient(api.app)
    first_voter = TestClient(api.app)
    second_voter = TestClient(api.app)
    login(streamer_client, streamer_key)
    login(first_voter, viewer_keys[0])
    login(second_voter, viewer_keys[1])
    round_id = streamer_client.post(f"/api/v1/streams/{stream_id}/voting-round/start").json()[
        "data"
    ]["id"]
    for voter, quest_id in zip((first_voter, second_voter), quest_ids, strict=True):
        assert (
            voter.post(
                f"/api/v1/voting-rounds/{round_id}/vote", json={"quest_id": quest_id}
            ).status_code
            == 200
        )
    expire_round(engine, round_id)

    def close_once(_):
        with TestClient(api.app) as client:
            return client.post(f"/api/v1/voting-rounds/{round_id}/close").json()["data"]

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(close_once, range(3)))
    assert {row["winning_quest_id"] for row in results} == {quest_ids[0]}
    with Session(engine) as db:
        row = db.get(VotingRound, round_id)
        assert row.status == "closed"
        assert row.winning_quest_id == quest_ids[0]


def test_websocket_replays_events_from_cursor_and_rest_returns_vote(client):
    api, engine = client
    stream_id, quest_ids, viewer_keys, _, streamer_key = seed_round(engine)
    login(api, viewer_keys[0])
    streamer_client = TestClient(api.app)
    login(streamer_client, streamer_key)
    round_id = streamer_client.post(f"/api/v1/streams/{stream_id}/voting-round/start").json()[
        "data"
    ]["id"]
    assert (
        api.post(
            f"/api/v1/voting-rounds/{round_id}/vote", json={"quest_id": quest_ids[0]}
        ).status_code
        == 200
    )
    with api.websocket_connect(f"/ws/streams/{stream_id}?since_version=1") as socket:
        event = socket.receive_json()
    assert event["type"] == "quest.vote_updated"
    assert event["version"] == 2
    assert event["data"]["quest_id"] == quest_ids[0]
    recovered = api.get(f"/api/v1/streams/{stream_id}/voting-round").json()["data"]
    assert recovered["my_vote"] == quest_ids[0]


def test_only_designated_streamer_can_prepare_winner_decision(client):
    api, engine = client
    stream_id, quest_ids, viewer_keys, streamer_wallet, streamer_key = seed_round(engine)
    with Session(engine) as db:
        stream = db.scalar(select(Stream).where(Stream.id == stream_id))
        round_row = VotingRound(
            stream_id=stream.id,
            status="closed",
            started_at=utcnow() - timedelta(minutes=2),
            ends_at=utcnow() - timedelta(minutes=1),
            closed_at=utcnow() - timedelta(minutes=1),
            winning_quest_id=quest_ids[0],
        )
        db.add(round_row)
        db.flush()
        winner = db.get(Quest, quest_ids[0])
        winner.voting_round_id = round_row.id
        winner.status = "selected"
        db.get(Quest, quest_ids[1]).voting_round_id = round_row.id
        db.commit()
    login(api, viewer_keys[0])
    assert (
        api.post(
            f"/api/v1/quests/{quest_ids[0]}/actions/prepare", json={"action": "accept"}
        ).status_code
        == 403
    )
    streamer_client = TestClient(api.app)
    login(streamer_client, streamer_key)
    prepared = streamer_client.post(
        f"/api/v1/quests/{quest_ids[0]}/actions/prepare", json={"action": "accept"}
    )
    assert prepared.status_code == 200
    assert prepared.json()["data"]["acceptance_deadline"]
    assert (
        streamer_client.post(
            f"/api/v1/quests/{quest_ids[1]}/actions/prepare", json={"action": "accept"}
        ).status_code
        == 409
    )
    assert (
        streamer_client.post(f"/api/v1/streams/{stream_id}/voting-round/start").status_code == 409
    )
