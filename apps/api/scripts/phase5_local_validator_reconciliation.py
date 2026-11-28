"""Development-only smoke: seeded API metadata plus real disposable Anchor transactions."""

import hashlib
import json
import os
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Evidence, LoginSession, Quest, Stream, User, VerificationJob, utcnow  # noqa: E402


def read_manifest() -> dict:
    manifest_path = Path(
        os.environ.get(
            "STREAMQUEST_PHASE5_API_MANIFEST", "/tmp/streamquest-phase5-api-manifest.json"
        )
    )
    if not manifest_path.is_file():
        raise SystemExit(f"Local Anchor manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if set(manifest.get("cases", {})) != {"success", "timeout"}:
        raise SystemExit("Manifest must contain the success and timeout test cases")
    return manifest


def seed_case(session: Session, case: dict) -> str:
    streamer = session.query(User).filter_by(wallet=case["streamer_wallet"]).one_or_none()
    if streamer is None:
        streamer = User(wallet=case["streamer_wallet"], role="streamer")
        session.add(streamer)
    creator = session.query(User).filter_by(wallet=case["creator_wallet"]).one_or_none()
    if creator is None:
        creator = User(wallet=case["creator_wallet"], role="viewer")
        session.add(creator)
    session.flush()

    stream = Stream(streamer_id=streamer.id, title="Phase 5 local validator", status="live")
    session.add(stream)
    session.flush()

    accepted_at = datetime.fromtimestamp(case["accepted_at"], timezone.utc)
    quest = Quest(
        stream_id=stream.id,
        creator_id=creator.id,
        creator_wallet=case["creator_wallet"],
        streamer_wallet=case["streamer_wallet"],
        quest_id=case["quest_id"],
        onchain_address=case["quest"],
        rules_hash=case["rules_hash"],
        title=f"Phase 5 {case['decision']} reconciliation",
        status="accepted",
        total_base_units=case["total_base_units"],
        game_slug="gta5",
        quest_type="RACE_WIN",
        completion_deadline=datetime.fromtimestamp(case["completion_deadline"], timezone.utc),
        verification_deadline=datetime.fromtimestamp(case["verification_deadline"], timezone.utc),
        created_at=accepted_at,
    )
    session.add(quest)
    session.flush()

    evidence_hash = case["evidence_hash"]
    evidence = Evidence(
        quest_id=quest.id,
        uploaded_by=streamer.id,
        storage_key=f"phase5-{case['decision'].lower()}-{secrets.token_hex(8)}",
        content_hash=evidence_hash,
        content_type="image/png",
        size_bytes=1,
        capture_started_at=accepted_at,
        capture_ended_at=accepted_at,
    )
    session.add(evidence)
    session.flush()

    job = VerificationJob(
        quest_id=quest.id,
        evidence_id=evidence.id,
        status="decision_ready" if case["decision"] == "SUCCESS" else "manual_review",
        result_json={"status": case["decision"], "evidence_hash": evidence_hash},
        review_deadline=(
            utcnow() + timedelta(minutes=5)
            if case["decision"] == "SUCCESS"
            else utcnow() - timedelta(seconds=1)
        ),
        created_at=accepted_at,
    )
    session.add(job)
    session.flush()
    return quest.id


def reconcile_until_finalized(client: TestClient, endpoint: str, signature: str) -> dict:
    for _ in range(30):
        response = client.post(endpoint, json={"signature": signature})
        if response.status_code != 200:
            raise SystemExit(f"Reconciliation failed: {response.status_code} {response.text}")
        result = response.json()["data"]
        if result["status"] == "finalized":
            return result
        if result["status"] != "pending":
            raise SystemExit(f"Unexpected reconciliation result: {result}")
        time.sleep(1)
    raise SystemExit(f"Transaction was not available at finalized commitment: {signature}")


def main() -> None:
    database_url = os.environ.get("STREAMQUEST_DATABASE_URL", "")
    if not database_url.startswith("postgresql+psycopg://"):
        raise SystemExit("Set STREAMQUEST_DATABASE_URL to the disposable PostgreSQL test database")
    if urlsplit(database_url).path != "/streamquest_test":
        raise SystemExit("Refusing to run: database name must be exactly streamquest_test")

    manifest = read_manifest()
    verifier_wallet = manifest["cases"]["success"]["verifier_wallet"]
    if manifest["cases"]["timeout"]["verifier_wallet"] != verifier_wallet:
        raise SystemExit("Anchor cases unexpectedly use different verifier wallets")
    settings = Settings(
        database_url=database_url,
        solana_rpc_url=os.environ.get("STREAMQUEST_SOLANA_RPC_URL", "http://127.0.0.1:8899"),
        solana_cluster="localnet",
        program_id=manifest["program_id"],
        reward_mint=manifest["reward_mint"],
        verifier_wallet=verifier_wallet,
        evidence_storage_dir="/tmp/streamquest-phase5-api-evidence",
    )
    engine = create_engine(database_url, pool_pre_ping=True)
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE verification_jobs, evidence, chain_actions, room_events, votes, voting_rounds, "
                "audit_logs, contributions, funding_intents, quests, streams, login_sessions, "
                "auth_nonces, users CASCADE"
            )
        )

    app = create_app(settings)
    with TestClient(app) as client, Session(engine) as session:
        verifier = User(wallet=verifier_wallet, role="viewer")
        session.add(verifier)
        session.flush()
        token = secrets.token_urlsafe(32)
        session.add(
            LoginSession(
                id=hashlib.sha256(token.encode()).hexdigest(),
                user_id=verifier.id,
                expires_at=utcnow() + timedelta(minutes=10),
            )
        )
        quest_ids = {name: seed_case(session, case) for name, case in manifest["cases"].items()}
        session.commit()
        client.cookies.set("sq_session", token)

        success_data = reconcile_until_finalized(
            client,
            f"/api/v1/quests/{quest_ids['success']}/verification/reconcile",
            manifest["cases"]["success"]["signature"],
        )
        if success_data["quest_status"] != "verified_success":
            raise SystemExit(f"Unexpected verifier reconciliation result: {success_data}")

        timeout_data = reconcile_until_finalized(
            client,
            f"/api/v1/quests/{quest_ids['timeout']}/verification/expire/reconcile",
            manifest["cases"]["timeout"]["signature"],
        )
        if timeout_data["quest_status"] != "refundable":
            raise SystemExit(f"Unexpected expiry reconciliation result: {timeout_data}")

        print(
            json.dumps(
                {
                    "rpc": settings.solana_rpc_url,
                    "program_id": settings.program_id,
                    "success": success_data,
                    "timeout": timeout_data,
                    "result": "PASS: actual local-validator transactions reconciled through API; seeded development metadata only",
                },
                indent=2,
            )
        )
    engine.dispose()


if __name__ == "__main__":
    main()
