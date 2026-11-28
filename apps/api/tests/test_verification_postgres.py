import base64
import hashlib
import json
import os
from datetime import timedelta
from pathlib import Path

import base58
import pytest
from fastapi.testclient import TestClient
from nacl.signing import SigningKey
from PIL import Image, ImageDraw
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from solders.keypair import Keypair

from app.config import Settings
from app.main import create_app
from app.models import Evidence, Quest, Stream, User, VerificationJob, utcnow


@pytest.fixture
def verification_client(tmp_path):
    url = os.getenv("STREAMQUEST_DATABASE_URL")
    if not url:
        pytest.skip("PostgreSQL integration database not configured")
    mint = os.environ["STREAMQUEST_REWARD_MINT"]
    verifier_wallet = str(Keypair().pubkey())
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE verification_jobs, evidence, chain_actions, room_events, votes, voting_rounds, "
                "audit_logs, contributions, funding_intents, quests, streams, login_sessions, auth_nonces, users CASCADE"
            )
        )
    settings = Settings(
        database_url=url,
        reward_mint=mint,
        verifier_wallet=verifier_wallet,
        evidence_storage_dir=str(tmp_path / "private-evidence"),
    )
    app = create_app(settings)
    with TestClient(app) as client:
        yield client, engine, settings
    engine.dispose()


def sign_in(client, key: SigningKey) -> str:
    wallet = base58.b58encode(bytes(key.verify_key)).decode()
    challenge = client.post(
        "/api/v1/auth/challenge", json={"wallet": wallet, "cluster": "localnet"}
    ).json()["data"]["message"]
    signature = base58.b58encode(key.sign(challenge.encode()).signature).decode()
    response = client.post(
        "/api/v1/auth/verify",
        json={"wallet": wallet, "message": challenge, "signature": signature},
    )
    assert response.status_code == 200
    return wallet


def seed_accepted_quest(engine, expected_name="DriftKing"):
    streamer_key = SigningKey.generate()
    creator_key = SigningKey.generate()
    streamer_wallet = base58.b58encode(bytes(streamer_key.verify_key)).decode()
    creator_wallet = base58.b58encode(bytes(creator_key.verify_key)).decode()
    verifier_key = SigningKey.generate()
    verifier_wallet = base58.b58encode(bytes(verifier_key.verify_key)).decode()
    admin_key = SigningKey.generate()
    admin_wallet = base58.b58encode(bytes(admin_key.verify_key)).decode()
    now = utcnow()
    with Session(engine) as session:
        streamer = User(wallet=streamer_wallet, role="streamer")
        creator = User(wallet=creator_wallet, role="viewer")
        verifier = User(wallet=verifier_wallet, role="viewer")
        admin = User(wallet=admin_wallet, role="admin")
        session.add_all([streamer, creator, verifier, admin])
        session.flush()
        stream = Stream(streamer_id=streamer.id, title="Verification room", status="live")
        session.add(stream)
        session.flush()
        quest = Quest(
            stream_id=stream.id,
            creator_id=creator.id,
            creator_wallet=creator_wallet,
            streamer_wallet=streamer_wallet,
            quest_id=71,
            onchain_address=str(Keypair().pubkey()),
            rules_hash="ab" * 32,
            title="Win the race",
            status="accepted",
            total_base_units=1_000_000,
            expected_player_name=expected_name,
            game_slug="gta5",
            quest_type="RACE_WIN",
            completion_deadline=now + timedelta(minutes=2),
            verification_deadline=now + timedelta(minutes=10),
        )
        session.add(quest)
        session.commit()
        return {
            "quest_id": quest.id,
            "stream_id": stream.id,
            "streamer_wallet": streamer_wallet,
            "streamer_key": streamer_key,
            "verifier_wallet": verifier_wallet,
            "verifier_key": verifier_key,
            "admin_wallet": admin_wallet,
            "admin_key": admin_key,
            "accepted_at": now - timedelta(minutes=1),
            "completion_deadline": now + timedelta(minutes=2),
            "verification_deadline": now + timedelta(minutes=10),
        }


def png_bytes(text_label="RACE RESULTS"):
    image = Image.new("RGB", (640, 360), "#101018")
    draw = ImageDraw.Draw(image)
    draw.text((30, 30), text_label, fill="white")
    return image


def upload(api, quest_id, timestamps, content=None, content_type="image/png"):
    image = png_bytes() if content is None else content
    import io

    if isinstance(image, bytes):
        payload = image
    else:
        data = io.BytesIO()
        image.save(data, format="PNG")
        payload = data.getvalue()
    return api.post(
        f"/api/v1/quests/{quest_id}/evidence",
        content=payload,
        headers={
            "content-type": content_type,
            "x-capture-started-at": timestamps[0].isoformat(),
            "x-capture-ended-at": timestamps[1].isoformat(),
        },
    )


def accepted_state(case):
    return {
        "status": "accepted",
        "mint": "test-mint",
        "total_funded": 1_000_000,
        "accepted_at": case["accepted_at"],
        "completion_deadline": case["completion_deadline"],
        "verification_deadline": case["verification_deadline"],
        "verifier_wallet": case["verifier_wallet"],
        "evidence_hash": "00" * 32,
    }


def test_streamer_upload_is_private_bounded_and_duplicate_blocked(verification_client, monkeypatch):
    api, engine, settings = verification_client
    case = seed_accepted_quest(engine)
    streamer_client = TestClient(api.app)
    sign_in(streamer_client, case["streamer_key"])

    import app.main as main

    monkeypatch.setattr(
        main,
        "get_finalized_quest_state",
        lambda *_: __import__("asyncio").sleep(0, result=accepted_state(case)),
    )
    capture = (utcnow() - timedelta(seconds=10), utcnow() - timedelta(seconds=9))
    fixture = Path(__file__).parent / "fixtures" / "real_gta" / "gta5-race-result-gtforums.jpg"
    capture_bytes = fixture.read_bytes()
    first = upload(
        streamer_client,
        case["quest_id"],
        capture,
        content=capture_bytes,
        content_type="image/jpeg",
    )
    assert first.status_code == 200
    body = first.json()["data"]
    assert body["status"] == "queued"
    assert body["content_type"] == "image/jpeg"
    assert body["content_hash"]

    downloaded = streamer_client.get(f"/api/v1/evidence/{body['evidence_id']}/content")
    assert downloaded.status_code == 200
    assert downloaded.headers["cache-control"] == "private, no-store"
    assert downloaded.content == capture_bytes
    duplicate = upload(
        streamer_client,
        case["quest_id"],
        capture,
        content=capture_bytes,
        content_type="image/jpeg",
    )
    assert duplicate.status_code == 409
    assert streamer_client.get(f"/api/v1/quests/{case['quest_id']}/evidence").status_code == 200
    with Session(engine) as session:
        assert session.scalar(select(Evidence.id).where(Evidence.quest_id == case["quest_id"]))
        assert (
            session.scalar(
                select(VerificationJob.status).where(VerificationJob.quest_id == case["quest_id"])
            )
            == "queued"
        )
        row = session.scalar(select(Evidence).where(Evidence.quest_id == case["quest_id"]))
        row.storage_key = "../outside.png"
        session.commit()
    assert streamer_client.get(f"/api/v1/evidence/{body['evidence_id']}/content").status_code == 404


@pytest.mark.skipif(
    not os.getenv("STREAMQUEST_TESSERACT_BINARY"),
    reason="Real OCR acceptance requires configured Tesseract",
)
@pytest.mark.parametrize(
    ("filename", "content_type", "player", "decision"),
    [
        ("gta5-race-result-cfx-forum.jpeg", "image/jpeg", "oakesfresh", "SUCCESS"),
        ("gta5-race-result-gtforums.jpg", "image/jpeg", "bimbi2388", "FAILURE"),
        ("gta5-race-result-gtforums.jpg", "image/jpeg", "NotAPlayer", "MANUAL_REVIEW"),
        ("gta5-midrace-no-results-gtaboom.jpg", "image/jpeg", "Megumin", "MANUAL_REVIEW"),
        ("gta5-race-result-ibtimes.png", "image/png", "Thomasblk2", "MANUAL_REVIEW"),
    ],
)
def test_real_screenshot_upload_worker_and_private_result(
    verification_client, monkeypatch, filename, content_type, player, decision
):
    # Only chain state is a synthetic fixture; storage, DB queue and OCR are real.
    api, engine, settings = verification_client
    case = seed_accepted_quest(engine, expected_name=player)
    streamer_client = TestClient(api.app)
    sign_in(streamer_client, case["streamer_key"])
    import app.main as main
    from app.verification_worker import process_one_job

    monkeypatch.setattr(
        main,
        "get_finalized_quest_state",
        lambda *_: __import__("asyncio").sleep(0, result=accepted_state(case)),
    )
    fixture = Path(__file__).parent / "fixtures" / "real_gta" / filename
    payload = fixture.read_bytes()
    capture = (utcnow() - timedelta(seconds=10), utcnow() - timedelta(seconds=9))
    response = upload(
        streamer_client, case["quest_id"], capture, content=payload, content_type=content_type
    )
    assert response.status_code == 200
    outcome = process_one_job(settings, engine)
    assert outcome is not None
    assert outcome[1] == ("manual_review" if decision == "MANUAL_REVIEW" else "decision_ready")
    result = streamer_client.get(f"/api/v1/quests/{case['quest_id']}/verification")
    assert result.status_code == 200
    assert result.json()["data"]["result"]["status"] == decision
    assert result.json()["data"]["result"]["evidence_hash"] == hashlib.sha256(payload).hexdigest()
    assert (
        upload(
            streamer_client, case["quest_id"], capture, content=payload, content_type=content_type
        ).status_code
        == 409
    )
    with Session(engine) as session:
        assert session.get(Quest, case["quest_id"]).status == "accepted"


@pytest.mark.parametrize("additional_rules", [None, "Use the same car for the whole race."])
def test_expected_player_name_and_optional_conditions_are_committed_to_rules_hash(
    verification_client, additional_rules
):
    api, engine, _settings = verification_client
    streamer_key = SigningKey.generate()
    sign_in(api, streamer_key)
    with Session(engine) as session:
        session.scalar(select(User)).role = "streamer"
        session.commit()
    stream_id = api.post("/api/v1/streams", json={"title": "Rules room"}).json()["data"]["id"]
    with Session(engine) as session:
        streamer_wallet = session.scalar(select(User)).wallet
    api.post("/api/v1/auth/logout")
    sign_in(api, SigningKey.generate())
    rules = {
        "template": "RACE_WIN",
        "title": "Win race",
        "expectedPlayerName": "DriftKing",
        "streamer": streamer_wallet,
        "streamId": stream_id,
        "questId": "808",
        "deadlines": {
            "funding": 100,
            "selection": 200,
            "acceptance": 300,
            "completion": 400,
            "verification": 500,
        },
    }
    if additional_rules:
        rules["additionalRules"] = additional_rules
    rules_json = json.dumps(rules, separators=(",", ":"))
    body = {
        "stream_id": stream_id,
        "quest_id": 808,
        "title": "Win race",
        "rules_json": rules_json,
        "rules_hash": hashlib.sha256(rules_json.encode()).hexdigest(),
        "expected_player_name": "DriftKing",
    }
    created = api.post("/api/v1/quests", json=body)
    assert created.status_code == 200
    quest_id = created.json()["data"]["id"]
    assert api.get(f"/api/v1/quests/{quest_id}").json()["data"]["additional_rules"] == additional_rules
    altered = api.post("/api/v1/quests", json={**body, "expected_player_name": "AnotherPlayer"})
    assert altered.status_code == 422
    altered_rules = json.dumps({**rules, "additionalRules": "Use a different car."})
    assert api.post("/api/v1/quests", json={**body, "rules_json": altered_rules}).status_code == 422


@pytest.mark.parametrize("additional_rules", [None, "Use first-person view throughout the race."])
def test_worker_routes_additional_race_rules_to_manual_review(
    verification_client, monkeypatch, additional_rules
):
    api, engine, settings = verification_client
    case = seed_accepted_quest(engine)
    with Session(engine) as session:
        session.get(Quest, case["quest_id"]).additional_rules = additional_rules
        session.commit()
    streamer_client = TestClient(api.app)
    sign_in(streamer_client, case["streamer_key"])
    import app.main as main
    import app.verification_worker as worker

    monkeypatch.setattr(
        main,
        "get_finalized_quest_state",
        lambda *_: __import__("asyncio").sleep(0, result=accepted_state(case)),
    )
    now = utcnow()
    assert (
        upload(
            streamer_client,
            case["quest_id"],
            (now - timedelta(seconds=10), now - timedelta(seconds=9)),
        ).status_code
        == 200
    )
    monkeypatch.setattr(
        worker,
        "extract_observations",
        lambda *_args, **_kwargs: (
            [
                {
                    "frame_index": 0,
                    "timestamp_seconds": None,
                    "text": "RACE RESULTS\n1st DriftKing",
                    "ocr_confidence": 92.0,
                }
            ],
            "Tesseract 5.test",
        ),
    )
    result = worker.process_one_job(settings, engine)
    assert result and result[1] == ("manual_review" if additional_rules else "decision_ready")
    verification = streamer_client.get(f"/api/v1/quests/{case['quest_id']}/verification")
    data = verification.json()["data"]
    assert data["result"]["status"] == ("MANUAL_REVIEW" if additional_rules else "SUCCESS")
    assert data["additional_rules"] == additional_rules
    if additional_rules:
        assert data["result"]["reasons"] == ["additional_race_rules"]


def test_manual_review_resolution_requires_admin_and_verifier_signature_reconciliation(
    verification_client, monkeypatch
):
    api, engine, settings = verification_client
    case = seed_accepted_quest(engine)
    streamer_client = TestClient(api.app)
    sign_in(streamer_client, case["streamer_key"])
    admin_key = case["admin_key"]
    admin_client = TestClient(api.app)
    sign_in(admin_client, admin_key)

    import app.main as main
    import app.verification_worker as worker

    monkeypatch.setattr(
        main,
        "get_finalized_quest_state",
        lambda *_: __import__("asyncio").sleep(0, result=accepted_state(case)),
    )
    now = utcnow()
    assert (
        upload(
            streamer_client,
            case["quest_id"],
            (now - timedelta(seconds=10), now - timedelta(seconds=9)),
        ).status_code
        == 200
    )
    monkeypatch.setattr(
        worker,
        "extract_observations",
        lambda *_args, **_kwargs: (
            [
                {
                    "frame_index": 0,
                    "timestamp_seconds": None,
                    "text": "race result unclear",
                    "ocr_confidence": 40.0,
                }
            ],
            "Tesseract 5.test",
        ),
    )
    assert worker.process_one_job(settings, engine)[1] == "manual_review"
    no_role = streamer_client.post(
        f"/api/v1/quests/{case['quest_id']}/verification/review",
        json={"decision": "SUCCESS", "note": "Race finish is clear from another source."},
    )
    assert no_role.status_code == 403
    reviewed = admin_client.post(
        f"/api/v1/quests/{case['quest_id']}/verification/review",
        json={"decision": "SUCCESS", "note": "Verified against the stream recording."},
    )
    assert reviewed.status_code == 200

    verifier_key = case["verifier_key"]
    verifier_wallet = case["verifier_wallet"]
    settings.verifier_wallet = verifier_wallet
    verifier_client = TestClient(api.app)
    sign_in(verifier_client, verifier_key)
    monkeypatch.setattr(
        main,
        "get_finalized_verifier_config",
        lambda *_: __import__("asyncio").sleep(
            0, result={"authorized_verifier": verifier_wallet, "reward_mint": settings.reward_mint}
        ),
    )
    prepared = verifier_client.post(f"/api/v1/quests/{case['quest_id']}/verification/prepare")
    assert prepared.status_code == 200
    instruction = prepared.json()["data"]["instruction"]
    assert base64.b64decode(instruction["data_base64"])[-1] == 1
    monkeypatch.setattr(
        main,
        "verify_verification_action",
        lambda *_args, **_kwargs: __import__("asyncio").sleep(
            0,
            result=(123, {**accepted_state(case), "status": "verified_success"}),
        ),
    )
    signature = "V" * 88
    reconciled = verifier_client.post(
        f"/api/v1/quests/{case['quest_id']}/verification/reconcile",
        json={"signature": signature},
    )
    assert reconciled.status_code == 200
    assert reconciled.json()["data"]["quest_status"] == "verified_success"
    again = verifier_client.post(
        f"/api/v1/quests/{case['quest_id']}/verification/reconcile",
        json={"signature": signature},
    )
    assert again.json()["data"]["status"] == "finalized"


def test_manual_review_timeout_reconciles_permissionless_refund_recovery(
    verification_client, monkeypatch
):
    api, engine, settings = verification_client
    case = seed_accepted_quest(engine)
    streamer_client = TestClient(api.app)
    sign_in(streamer_client, case["streamer_key"])
    import app.main as main
    import app.verification_worker as worker

    monkeypatch.setattr(
        main,
        "get_finalized_quest_state",
        lambda *_: __import__("asyncio").sleep(0, result=accepted_state(case)),
    )
    now = utcnow()
    assert (
        upload(
            streamer_client,
            case["quest_id"],
            (now - timedelta(seconds=10), now - timedelta(seconds=9)),
        ).status_code
        == 200
    )
    monkeypatch.setattr(
        worker,
        "extract_observations",
        lambda *_args, **_kwargs: ([{"text": "", "ocr_confidence": None}], "Tesseract 5.test"),
    )
    assert worker.process_one_job(settings, engine)[1] == "manual_review"
    with Session(engine) as session:
        job = session.scalar(
            select(VerificationJob).where(VerificationJob.quest_id == case["quest_id"])
        )
        job.review_deadline = utcnow() - timedelta(seconds=1)
        session.commit()
    expired_state = {
        **accepted_state(case),
        "verification_deadline": utcnow() - timedelta(seconds=2),
    }
    monkeypatch.setattr(
        main,
        "get_finalized_quest_state",
        lambda *_: __import__("asyncio").sleep(0, result=expired_state),
    )
    prepared = streamer_client.post(
        f"/api/v1/quests/{case['quest_id']}/verification/expire/prepare"
    )
    assert prepared.status_code == 200
    assert base64.b64decode(prepared.json()["data"]["instruction"]["data_base64"])
    monkeypatch.setattr(
        main,
        "verify_verification_expiry",
        lambda *_args, **_kwargs: __import__("asyncio").sleep(
            0, result=(124, {**expired_state, "status": "refundable"})
        ),
    )
    recovered = streamer_client.post(
        f"/api/v1/quests/{case['quest_id']}/verification/expire/reconcile",
        json={"signature": "R" * 88},
    )
    assert recovered.status_code == 200
    assert recovered.json()["data"]["quest_status"] == "refundable"
    with Session(engine) as session:
        quest = session.get(Quest, case["quest_id"])
        assert quest.status == "refundable"
        assert quest.verification_deadline == expired_state["verification_deadline"]
        assert (
            session.scalar(
                select(VerificationJob.status).where(VerificationJob.quest_id == case["quest_id"])
            )
            == "timed_out"
        )
