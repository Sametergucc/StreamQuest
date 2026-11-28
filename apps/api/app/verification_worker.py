"""Single-job worker for bounded evidence OCR and GTA5Adapter decisions."""

import argparse
import hashlib
import time
from datetime import timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import engine_for
from app.evidence_storage import private_storage_root
from app.models import Evidence, Quest, RoomEvent, Stream, VerificationJob, utcnow
from app.verification import (
    ADAPTER_VERSION,
    ENGINE_VERSION,
    EvidenceError,
    GTA5Adapter,
    OCRUnavailable,
    extract_observations,
    inspect_media,
)


STALE_AFTER = timedelta(minutes=10)


def process_one_job(settings: Settings, engine=None) -> tuple[str, str] | None:
    engine = engine or engine_for(settings)
    now = utcnow()
    with Session(engine) as session:
        stale_before = now - STALE_AFTER
        job = session.scalar(
            select(VerificationJob)
            .where(
                or_(
                    VerificationJob.status == "queued",
                    and_(
                        VerificationJob.status == "processing",
                        VerificationJob.started_at < stale_before,
                    ),
                )
            )
            .order_by(VerificationJob.created_at, VerificationJob.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job is None:
            return None
        job.status = "processing"
        job.attempts += 1
        job.started_at = now
        session.commit()
        job_id = job.id
        evidence_id = job.evidence_id

    with Session(engine) as session:
        job = session.get(VerificationJob, job_id)
        evidence = session.get(Evidence, evidence_id)
        quest = session.get(Quest, job.quest_id)
        root = private_storage_root(settings)
        path = (root / evidence.storage_key).resolve()
        if path.parent != root or not path.is_file():
            return _manual_review(
                session, job, "evidence_storage_unavailable", None, [], ENGINE_VERSION
            )
        try:
            digest = hashlib.sha256()
            with path.open("rb") as stored_file:
                for chunk in iter(lambda: stored_file.read(1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != evidence.content_hash:
                return _manual_review(
                    session, job, "evidence_integrity_check_failed", None, [], ENGINE_VERSION
                )
            media = inspect_media(
                path,
                ffprobe_binary=settings.ffprobe_binary,
                max_image_bytes=settings.max_evidence_image_bytes,
                max_video_bytes=settings.max_evidence_video_bytes,
                max_video_seconds=settings.max_evidence_video_seconds,
            )
            observations, engine_version = extract_observations(
                path,
                media,
                tesseract_binary=settings.tesseract_binary,
                language=settings.ocr_language,
                ffmpeg_binary=settings.ffmpeg_binary,
                data_dir=settings.tesseract_data_dir,
                expected_player_name=quest.expected_player_name,
                working_dir=root,
            )
            if quest.additional_rules:
                return _manual_review(
                    session, job, "additional_race_rules", None, observations, engine_version
                )
            decision = GTA5Adapter().verify_quest(quest.expected_player_name, observations)
        except (EvidenceError, OCRUnavailable) as exc:
            reason = (
                "ocr_unavailable" if isinstance(exc, OCRUnavailable) else "media_processing_failed"
            )
            return _manual_review(session, job, reason, None, [], ENGINE_VERSION)
        except Exception:
            return _manual_review(session, job, "worker_processing_error", None, [], ENGINE_VERSION)

        decision["evidence_hash"] = evidence.content_hash
        decision["engine_version"] = engine_version
        decision["review_deadline"] = job.review_deadline.isoformat()
        job.result_json = decision
        job.confidence = decision["confidence"]
        job.adapter_version = ADAPTER_VERSION
        job.engine_version = engine_version[:32]
        job.completed_at = utcnow()
        job.status = (
            "decision_ready" if decision["status"] in ("SUCCESS", "FAILURE") else "manual_review"
        )
        _append_room_event(session, quest, job.status)
        session.commit()
        return job.id, job.status


def _manual_review(
    session: Session,
    job: VerificationJob,
    reason: str,
    confidence: float | None,
    observations: list[dict],
    engine_version: str,
) -> tuple[str, str]:
    job.result_json = {
        "status": "MANUAL_REVIEW",
        "game": "gta5",
        "quest_type": "RACE_WIN",
        "observations": observations,
        "evidence_hash": session.get(Evidence, job.evidence_id).content_hash,
        "confidence": confidence,
        "confidence_kind": "unavailable",
        "requires_manual_review": True,
        "reasons": [reason],
        "adapter_version": ADAPTER_VERSION,
        "engine_version": engine_version,
        "review_deadline": job.review_deadline.isoformat(),
    }
    job.confidence = confidence
    job.status = "manual_review"
    job.adapter_version = ADAPTER_VERSION
    job.engine_version = engine_version
    job.completed_at = utcnow()
    quest = session.get(Quest, job.quest_id)
    _append_room_event(session, quest, job.status)
    session.commit()
    return job.id, job.status


def _append_room_event(session: Session, quest: Quest, status: str) -> None:
    stream = session.scalar(select(Stream).where(Stream.id == quest.stream_id).with_for_update())
    stream.version += 1
    session.add(
        RoomEvent(
            stream_id=stream.id,
            quest_id=quest.id,
            version=stream.version,
            event_type="quest.verification_status",
            data={"quest_id": quest.id, "verification_status": status},
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Process private StreamQuest evidence jobs")
    parser.add_argument("--once", action="store_true", help="Process at most one queued job")
    parser.add_argument("--poll-seconds", type=float, default=2.0)
    args = parser.parse_args()
    settings = Settings()
    engine = engine_for(settings)
    try:
        while True:
            result = process_one_job(settings, engine)
            if result:
                print(f"verification job {result[0]}: {result[1]}", flush=True)
            elif args.once:
                return
            else:
                time.sleep(max(0.25, min(args.poll_seconds, 60.0)))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
