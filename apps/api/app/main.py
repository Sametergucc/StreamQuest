import asyncio
import base64
import hashlib
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import create_challenge, current_user, require_role, verify_challenge
from app.broadcast_challenges import register_broadcast_challenge_routes
from app.broadcasts import GameSlug, video_source
from app.chain import (
    config_address,
    quest_pda,
    verify_funding,
    verify_quest_action,
    contribution_pda,
    get_finalized_quest_state,
    get_finalized_verifier_config,
    EXPIRE_QUEST_DISCRIMINATOR,
    SUBMIT_VERIFICATION_DISCRIMINATOR,
    vault_address,
    verify_verification_action,
    verify_verification_expiry,
    rpc,
)
from app.config import Settings, reward_decimals
from app.db import engine_for, session_for
from app.evidence_storage import EvidenceError, private_storage_root, store_stream
from app.models import (
    Audit,
    ChainAction,
    Contribution,
    Evidence,
    Intent,
    LoginSession,
    Quest,
    RoomEvent,
    Stream,
    User,
    Vote,
    VotingRound,
    VerificationJob,
    uid,
    utcnow,
)
from app.verification import OCRUnavailable
from app.settlement import register_settlement_routes


class ChallengeIn(BaseModel):
    wallet: str = Field(min_length=32, max_length=44)
    cluster: Literal["localnet", "devnet"]


class VerifyIn(BaseModel):
    wallet: str = Field(min_length=32, max_length=44)
    message: str = Field(min_length=1, max_length=2048)
    signature: str = Field(min_length=80, max_length=88)


class StreamIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    game_slug: GameSlug = "gta5"
    broadcast_url: str | None = Field(default=None, min_length=1, max_length=512)
    activate_streamer: bool = False


def stream_data(row: Stream, streamer_wallet: str):
    return {
        "id": row.id,
        "title": row.title,
        "status": row.status,
        "game_slug": row.game_slug,
        "streamer_wallet": streamer_wallet,
        "version": row.version,
        "video_provider": row.video_provider,
        "video_id": row.video_id,
    }


class QuestIn(BaseModel):
    stream_id: str
    quest_id: int = Field(ge=0, le=2**64 - 1)
    title: str = Field(min_length=1, max_length=120)
    rules_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    rules_json: str | None = Field(default=None, max_length=2048)
    expected_player_name: str | None = Field(default=None, min_length=1, max_length=32)


class PrepareIn(BaseModel):
    quest_id: str
    amount: int = Field(gt=0, le=2**63 - 1)


class ReconcileIn(BaseModel):
    intent_id: str
    signature: str = Field(min_length=80, max_length=88)


class VoteIn(BaseModel):
    quest_id: str


class ActionIn(BaseModel):
    action: str = Field(pattern=r"^(select|mark_refundable|accept|reject)$")


class ActionReconcileIn(BaseModel):
    signature: str = Field(min_length=80, max_length=88)


class VerificationResolveIn(BaseModel):
    decision: str = Field(pattern=r"^(SUCCESS|FAILURE)$")
    note: str = Field(min_length=8, max_length=1000)


class VerificationReconcileIn(BaseModel):
    signature: str = Field(min_length=80, max_length=88)


def parse_capture_timestamp(value: str | None, label: str) -> datetime:
    if not value:
        raise HTTPException(422, f"{label} timestamp is required")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(422, f"{label} timestamp is invalid") from exc
    if result.tzinfo is None:
        raise HTTPException(422, f"{label} timestamp must include a timezone")
    return result.astimezone(timezone.utc)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = engine_for(settings)

    def check_sol_reward_database() -> None:
        with Session(engine) as session:
            incompatible_quest = session.scalar(
                select(Quest.id)
                .where(or_(Quest.reward_mint.is_(None), Quest.reward_mint != settings.reward_mint))
                .limit(1)
            )
        if incompatible_quest:
            raise RuntimeError("Use a separate database for the SOL reward deployment")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settings.solana_cluster == "devnet":
            genesis = await rpc(settings.solana_rpc_url, "getGenesisHash", [])
            if genesis != "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG":
                raise RuntimeError("Configured RPC is not Solana Devnet")
        if settings.reward_asset == "SOL":
            await get_finalized_verifier_config(
                settings.solana_rpc_url, settings.program_id, settings.reward_mint
            )
            await asyncio.to_thread(check_sol_reward_database)
        yield

    app = FastAPI(title="StreamQuest API", version="0.7.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["content-type", "x-capture-started-at", "x-capture-ended-at"],
    )

    def db():
        yield from session_for(engine)

    def user(
        session: Session = Depends(db),
        sq_session: str | None = Cookie(default=None, alias=settings.session_cookie),
    ):
        return current_user(session, sq_session)

    def add_event(
        session: Session,
        stream: Stream,
        event_type: str,
        data: dict,
        quest_id: str | None = None,
    ):
        stream.version += 1
        session.add(
            RoomEvent(
                stream_id=stream.id,
                quest_id=quest_id,
                version=stream.version,
                event_type=event_type,
                data=data,
            )
        )

    def round_payload(session: Session, row: VotingRound | None, actor_id: str | None = None):
        if row is None:
            return None
        counts = dict(
            session.execute(
                select(Vote.quest_id, func.count(Vote.id))
                .where(Vote.voting_round_id == row.id)
                .group_by(Vote.quest_id)
            ).all()
        )
        candidates = session.scalars(
            select(Quest).where(Quest.voting_round_id == row.id).order_by(Quest.id)
        ).all()
        total_votes = sum(counts.values())
        return {
            "id": row.id,
            "stream_id": row.stream_id,
            "status": row.status,
            "started_at": row.started_at.isoformat(),
            "ends_at": row.ends_at.isoformat(),
            "closed_at": row.closed_at.isoformat() if row.closed_at else None,
            "winning_quest_id": row.winning_quest_id,
            "version": row.version,
            "total_votes": total_votes,
            "my_vote": session.scalar(
                select(Vote.quest_id).where(
                    Vote.voting_round_id == row.id, Vote.user_id == actor_id
                )
            )
            if actor_id
            else None,
            "quests": [
                {
                    "id": quest.id,
                    "title": quest.title,
                    "reward_mint": quest.reward_mint,
                    "additional_rules": quest.additional_rules,
                    "status": quest.status,
                    "vote_count": counts.get(quest.id, 0),
                    "total_base_units": str(quest.total_base_units),
                    "first_funded_at": quest.first_funded_at.isoformat()
                    if quest.first_funded_at
                    else None,
                    "streamer_wallet": quest.streamer_wallet,
                    "acceptance_deadline": quest.acceptance_deadline.isoformat()
                    if quest.acceptance_deadline
                    else None,
                    "refund_transition_pending": quest.refund_transition_pending,
                    "is_round_winner": row.winning_quest_id == quest.id,
                }
                for quest in candidates
            ],
        }

    def close_round_locked(session: Session, stream: Stream, round_row: VotingRound):
        if round_row.status != "open":
            return round_row
        now = utcnow()
        if now < round_row.ends_at:
            raise HTTPException(409, "Voting round has not reached its deadline")
        candidates = session.scalars(
            select(Quest)
            .where(
                Quest.voting_round_id == round_row.id,
                Quest.status == "funded",
                Quest.total_base_units > 0,
            )
            .with_for_update()
        ).all()
        counts = dict(
            session.execute(
                select(Vote.quest_id, func.count(Vote.id))
                .where(Vote.voting_round_id == round_row.id)
                .group_by(Vote.quest_id)
            ).all()
        )
        candidates.sort(
            key=lambda quest: (
                -counts.get(quest.id, 0),
                -quest.total_base_units,
                (0, quest.first_funding_slot)
                if quest.first_funding_slot is not None
                else (1, quest.first_funded_at or quest.created_at),
                quest.id,
            )
        )
        winner = candidates[0] if candidates else None
        round_row.status = "closed" if winner else "empty"
        round_row.closed_at = now
        round_row.winning_quest_id = winner.id if winner else None
        round_row.version += 1
        for loser in candidates[1:]:
            # This is an off-chain eligibility intent. The quest remains funded
            # until the coordinator's finalized mark_refundable instruction.
            loser.refund_transition_pending = True
        add_event(
            session,
            stream,
            "voting.ended",
            {
                "round_id": round_row.id,
                "winning_quest_id": winner.id if winner else None,
                "selection_status": "pending_chain" if winner else "no_eligible_quest",
                "scores": [
                    {"quest_id": quest.id, "votes": counts.get(quest.id, 0)} for quest in candidates
                ],
            },
            winner.id if winner else None,
        )
        return round_row

    def locked_stream(session: Session, stream_id: str):
        stream = session.scalar(select(Stream).where(Stream.id == stream_id).with_for_update())
        if stream is None:
            raise HTTPException(404, "Stream not found")
        return stream

    def action_preconditions(session: Session, actor: User, quest: Quest, action: str):
        now = utcnow()
        round_row = (
            session.get(VotingRound, quest.voting_round_id) if quest.voting_round_id else None
        )
        if round_row is None or round_row.status not in ("closed", "empty"):
            raise HTTPException(409, "Quest has no closed voting round")
        if action in ("select", "mark_refundable"):
            if not settings.coordinator_wallet or actor.wallet != settings.coordinator_wallet:
                raise HTTPException(403, "Connected wallet is not the configured coordinator")
            if action == "select":
                if round_row.winning_quest_id != quest.id or quest.status != "funded":
                    raise HTTPException(409, "Only the closed round winner can be selected")
                if not quest.funding_deadline or not quest.selection_deadline:
                    raise HTTPException(409, "On-chain deadlines have not been reconciled")
                if now < quest.funding_deadline or now >= quest.selection_deadline:
                    raise HTTPException(409, "Quest is outside its on-chain selection window")
            else:
                if round_row.winning_quest_id == quest.id or not quest.refund_transition_pending:
                    raise HTTPException(409, "Quest is not an eligible losing candidate")
                if (
                    quest.status != "funded"
                    or not quest.funding_deadline
                    or now < quest.funding_deadline
                ):
                    raise HTTPException(
                        409, "Quest is not yet eligible for the on-chain refund transition"
                    )
        else:
            if round_row.winning_quest_id != quest.id or quest.status != "selected":
                raise HTTPException(
                    409, "Only the on-chain selected quest can receive a streamer decision"
                )
            stream = session.get(Stream, quest.stream_id)
            if actor.id != stream.streamer_id or actor.wallet != quest.streamer_wallet:
                raise HTTPException(403, "Only this stream's designated streamer can decide")
            if not quest.acceptance_deadline or now >= quest.acceptance_deadline:
                raise HTTPException(409, "Streamer acceptance deadline has passed")
        return round_row

    @app.get("/health")
    def health():
        return {"data": {"status": "ok"}}

    @app.get("/ready")
    def ready(session: Session = Depends(db)):
        session.execute(text("SELECT 1"))
        return {"data": {"status": "ready"}}

    @app.get("/api/v1/blockchain/config")
    def blockchain_config():
        return {
            "data": {
                "cluster": settings.solana_cluster,
                "program_id": settings.program_id,
                "reward_mint": settings.reward_mint,
                "reward_asset": settings.reward_asset,
                "reward_decimals": reward_decimals(settings.reward_mint),
                "coordinator_wallet": settings.coordinator_wallet,
                "verifier_wallet": settings.verifier_wallet,
            }
        }

    @app.post("/api/v1/auth/challenge")
    def challenge(body: ChallengeIn, session: Session = Depends(db)):
        if body.cluster != settings.solana_cluster:
            raise HTTPException(422, "Wrong cluster")
        message, expiry = create_challenge(session, body.wallet, body.cluster, settings.auth_domain)
        return {"data": {"message": message, "expires_at": expiry}}

    @app.post("/api/v1/auth/verify")
    def verify(body: VerifyIn, response: Response, session: Session = Depends(db)):
        token = verify_challenge(
            session,
            body.wallet,
            body.message,
            body.signature,
            domain=settings.auth_domain,
            cluster=settings.solana_cluster,
        )
        response.set_cookie(
            settings.session_cookie,
            token,
            httponly=True,
            secure=settings.cookie_secure,
            samesite="lax",
            max_age=43200,
        )
        return {"data": {"authenticated": True}}

    @app.post("/api/v1/auth/logout")
    def logout(
        response: Response,
        session: Session = Depends(db),
        sq_session: str | None = Cookie(default=None, alias=settings.session_cookie),
    ):
        import hashlib

        if sq_session:
            row = session.get(LoginSession, hashlib.sha256(sq_session.encode()).hexdigest())
            if row:
                row.revoked_at = utcnow()
                session.commit()
        response.delete_cookie(settings.session_cookie)
        return {"data": {"authenticated": False}}

    @app.get("/api/v1/auth/me")
    def me(actor: User = Depends(user)):
        return {"data": {"id": actor.id, "wallet": actor.wallet, "role": actor.role}}

    @app.post("/api/v1/streams")
    def create_stream(body: StreamIn, actor: User = Depends(user), session: Session = Depends(db)):
        activate_streamer = (
            settings.local_streamer_signup and body.activate_streamer
            and body.broadcast_url is not None and actor.role == "viewer"
        )
        if not activate_streamer and actor.role not in {"streamer", "admin"}:
            raise HTTPException(
                403, "This wallet needs streamer access. Ask the StreamQuest operator to enable it."
            )
        title = body.title.strip()
        if not title:
            raise HTTPException(422, "Enter a room title.")
        provider, video_id = video_source(body.broadcast_url) if body.broadcast_url else (None, None)
        if activate_streamer:
            # Refresh the role under lock so a concurrent operator assignment is preserved.
            locked_actor = session.scalar(
                select(User).where(User.id == actor.id).with_for_update()
                .execution_options(populate_existing=True)
            )
            if locked_actor is None:
                raise HTTPException(401, "User unavailable")
            actor = locked_actor
            if actor.role == "viewer":
                actor.role = "streamer"
            require_role(actor, "streamer", "admin")
        row = Stream(
            streamer_id=actor.id, title=title, game_slug=body.game_slug,
            video_provider=provider, video_id=video_id, status="live" if provider else "draft",
        )
        session.add(row)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_streams_open_per_game":
                raise HTTPException(409, "You already have an open room for this game.") from exc
            raise
        return {"data": stream_data(row, actor.wallet)}

    @app.get("/api/v1/streams")
    def list_streams(
        game_slug: GameSlug, limit: int = Query(24, ge=1, le=50),
        offset: int = Query(0, ge=0), session: Session = Depends(db),
    ):
        rows = session.execute(
            select(Stream, User.wallet).join(User, Stream.streamer_id == User.id)
            .where(Stream.game_slug == game_slug, Stream.status == "live", Stream.video_id.is_not(None))
            .order_by(Stream.created_at.desc(), Stream.id.desc()).offset(offset).limit(limit + 1)
        ).all()
        return {"data": {
            "rooms": [stream_data(row, wallet) for row, wallet in rows[:limit]],
            "has_more": len(rows) > limit,
        }}

    @app.get("/api/v1/streams/{stream_id}")
    def get_stream(stream_id: str, session: Session = Depends(db)):
        row = session.get(Stream, stream_id)
        if row is None:
            raise HTTPException(404, "Stream not found")
        streamer = session.get(User, row.streamer_id)
        return {"data": stream_data(row, streamer.wallet)}

    @app.post("/api/v1/streams/{stream_id}/end")
    def end_stream(stream_id: str, actor: User = Depends(user), session: Session = Depends(db)):
        row = session.scalar(select(Stream).where(Stream.id == stream_id).with_for_update())
        if row is None:
            raise HTTPException(404, "Stream not found")
        if row.streamer_id != actor.id:
            raise HTTPException(403, "Only the room creator can close this broadcast room.")
        if row.video_id is None:
            raise HTTPException(409, "This room has no broadcast to close.")
        if row.status != "ended":
            row.status = "ended"
            session.commit()
        return {"data": stream_data(row, actor.wallet)}

    @app.get("/api/v1/streams/{stream_id}/voting-round")
    def get_stream_round(
        stream_id: str,
        session: Session = Depends(db),
        sq_session: str | None = Cookie(default=None, alias=settings.session_cookie),
    ):
        if session.get(Stream, stream_id) is None:
            raise HTTPException(404, "Stream not found")
        row = session.scalar(
            select(VotingRound)
            .where(VotingRound.stream_id == stream_id)
            .order_by(VotingRound.started_at.desc())
            .limit(1)
        )
        actor_id = None
        if sq_session:
            try:
                actor_id = current_user(session, sq_session).id
            except HTTPException:
                pass
        return {"data": round_payload(session, row, actor_id)}

    @app.get("/api/v1/streams/{stream_id}/quests")
    def get_stream_quests(stream_id: str, session: Session = Depends(db)):
        if session.get(Stream, stream_id) is None:
            raise HTTPException(404, "Stream not found")
        rows = session.scalars(
            select(Quest)
            .where(
                Quest.stream_id == stream_id, Quest.status.in_(("funded", "selected", "accepted"))
            )
            .order_by(Quest.first_funding_slot.asc().nulls_last(), Quest.first_funded_at, Quest.id)
        ).all()
        return {
            "data": [
                {
                    "id": quest.id,
                    "title": quest.title,
                    "reward_mint": quest.reward_mint,
                    "additional_rules": quest.additional_rules,
                    "status": quest.status,
                    "total_base_units": str(quest.total_base_units),
                    "first_funded_at": quest.first_funded_at.isoformat()
                    if quest.first_funded_at
                    else None,
                    "funding_deadline": quest.funding_deadline.isoformat()
                    if quest.funding_deadline
                    else None,
                    "selection_deadline": quest.selection_deadline.isoformat()
                    if quest.selection_deadline
                    else None,
                    "acceptance_deadline": quest.acceptance_deadline.isoformat()
                    if quest.acceptance_deadline
                    else None,
                    "voting_round_id": quest.voting_round_id,
                    "refund_transition_pending": quest.refund_transition_pending,
                }
                for quest in rows
            ]
        }

    @app.post("/api/v1/streams/{stream_id}/voting-round/start")
    def start_stream_round(
        stream_id: str, actor: User = Depends(user), session: Session = Depends(db)
    ):
        stream = locked_stream(session, stream_id)
        if actor.id != stream.streamer_id and actor.wallet != settings.coordinator_wallet:
            raise HTTPException(
                403, "Only the stream owner or configured coordinator can start a round"
            )
        now = utcnow()
        open_round = session.scalar(
            select(VotingRound)
            .where(VotingRound.stream_id == stream_id, VotingRound.status == "open")
            .with_for_update()
        )
        if open_round and open_round.ends_at > now:
            return {"data": round_payload(session, open_round, actor.id)}
        if open_round:
            close_round_locked(session, stream, open_round)
            session.commit()
            return {"data": round_payload(session, open_round, actor.id)}
        active = session.scalar(
            select(Quest.id)
            .join(VotingRound, VotingRound.winning_quest_id == Quest.id)
            .where(
                VotingRound.stream_id == stream_id,
                VotingRound.status == "closed",
                Quest.status.in_(("funded", "selected", "accepted", "verified_success")),
            )
            .limit(1)
        )
        if active:
            raise HTTPException(
                409, "The previous selected quest still needs its on-chain decision"
            )
        ends_at = now + timedelta(seconds=60)
        candidates = session.scalars(
            select(Quest)
            .where(
                Quest.stream_id == stream_id,
                Quest.voting_round_id.is_(None),
                Quest.status == "funded",
                Quest.total_base_units > 0,
                Quest.funding_deadline.is_not(None),
                Quest.selection_deadline.is_not(None),
                Quest.funding_deadline <= now,
                Quest.selection_deadline > ends_at,
            )
            .order_by(Quest.first_funded_at, Quest.id)
            .with_for_update()
        ).all()
        if not candidates:
            session.rollback()
            raise HTTPException(409, "No funded quests are inside the on-chain voting window")
        row = VotingRound(
            id=uid(),
            stream_id=stream_id,
            status="open",
            started_at=now,
            ends_at=ends_at,
            version=1,
        )
        session.add(row)
        session.flush()
        for quest in candidates:
            quest.voting_round_id = row.id
        add_event(
            session,
            stream,
            "voting.started",
            {"round_id": row.id, "ends_at": row.ends_at.isoformat()},
        )
        session.commit()
        return {"data": round_payload(session, row, actor.id)}

    @app.post("/api/v1/voting-rounds/{round_id}/vote")
    def cast_vote(
        round_id: str,
        body: VoteIn,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        round_row = session.get(VotingRound, round_id)
        if round_row is None:
            raise HTTPException(404, "Voting round not found")
        stream = locked_stream(session, round_row.stream_id)
        if stream.video_id is not None and actor.id == stream.streamer_id:
            raise HTTPException(403, "Viewers vote on challenges for this room.")
        round_row = session.scalar(
            select(VotingRound).where(VotingRound.id == round_id).with_for_update()
        )
        if round_row.status != "open" or utcnow() >= round_row.ends_at:
            raise HTTPException(409, "Voting round is closed")
        quest = session.scalar(
            select(Quest).where(
                Quest.id == body.quest_id,
                Quest.stream_id == round_row.stream_id,
                Quest.voting_round_id == round_id,
                Quest.status == "funded",
                Quest.total_base_units > 0,
            )
        )
        if quest is None:
            raise HTTPException(422, "Quest is not eligible in this voting round")
        vote = session.scalar(
            select(Vote)
            .where(Vote.voting_round_id == round_id, Vote.user_id == actor.id)
            .with_for_update()
        )
        now = utcnow()
        changed = vote is None or vote.quest_id != quest.id
        if vote is None:
            vote = Vote(
                id=uid(),
                voting_round_id=round_id,
                stream_id=round_row.stream_id,
                quest_id=quest.id,
                user_id=actor.id,
                created_at=now,
                updated_at=now,
            )
            session.add(vote)
        elif changed:
            vote.quest_id = quest.id
            vote.updated_at = now
        if changed:
            add_event(
                session,
                stream,
                "quest.vote_updated",
                {"round_id": round_id, "quest_id": quest.id},
                quest.id,
            )
            round_row.version += 1
        session.commit()
        return {"data": round_payload(session, round_row, actor.id)}

    @app.post("/api/v1/voting-rounds/{round_id}/close")
    def close_stream_round(round_id: str, session: Session = Depends(db)):
        initial = session.get(VotingRound, round_id)
        if initial is None:
            raise HTTPException(404, "Voting round not found")
        stream = locked_stream(session, initial.stream_id)
        row = session.scalar(
            select(VotingRound).where(VotingRound.id == round_id).with_for_update()
        )
        close_round_locked(session, stream, row)
        session.commit()
        return {"data": round_payload(session, row)}

    @app.get("/api/v1/voting-rounds/{round_id}/results")
    def get_round_results(round_id: str, session: Session = Depends(db)):
        row = session.get(VotingRound, round_id)
        if row is None:
            raise HTTPException(404, "Voting round not found")
        return {"data": round_payload(session, row)}

    @app.post("/api/v1/quests")
    def create_quest(body: QuestIn, actor: User = Depends(user), session: Session = Depends(db)):
        stream = session.get(Stream, body.stream_id)
        if stream is None:
            raise HTTPException(404, "Stream not found")
        if stream.game_slug != "gta5":
            raise HTTPException(422, "Race quests are available in GTA V rooms.")
        if stream.status == "ended":
            raise HTTPException(409, "This broadcast room is closed.")
        if stream.video_id is not None and actor.id == stream.streamer_id:
            raise HTTPException(403, "Viewers propose challenges for this room.")
        expected_player_name = (
            body.expected_player_name.strip() if body.expected_player_name else None
        )
        if expected_player_name == "":
            raise HTTPException(422, "Expected player name cannot be blank")
        streamer = session.get(User, stream.streamer_id)
        additional_rules = None
        if body.rules_json is not None:
            if hashlib.sha256(body.rules_json.encode()).hexdigest() != body.rules_hash:
                raise HTTPException(422, "Rules JSON does not match the on-chain rules hash")
            try:
                rules = json.loads(body.rules_json)
            except json.JSONDecodeError as exc:
                raise HTTPException(422, "Rules JSON is invalid") from exc
            expected_keys = {
                "template",
                "title",
                "expectedPlayerName",
                "streamer",
                "streamId",
                "questId",
                "deadlines",
            }
            deadlines = rules.get("deadlines") if isinstance(rules, dict) else None
            if isinstance(rules, dict) and "additionalRules" in rules:
                expected_keys.add("additionalRules")
                additional_rules = rules["additionalRules"]
                if (
                    not isinstance(additional_rules, str)
                    or not 1 <= len(additional_rules) <= 320
                    or additional_rules != additional_rules.strip()
                    or "\x00" in additional_rules
                ):
                    raise HTTPException(422, "Enter up to 320 characters of additional race rules")
            if (
                not isinstance(rules, dict)
                or set(rules) != expected_keys
                or rules.get("template") != "RACE_WIN"
                or rules.get("title") != body.title
                or rules.get("expectedPlayerName") != expected_player_name
                or rules.get("streamer") != streamer.wallet
                or rules.get("streamId") != body.stream_id
                or rules.get("questId") != str(body.quest_id)
                or not isinstance(deadlines, dict)
                or set(deadlines)
                != {"funding", "selection", "acceptance", "completion", "verification"}
                or any(type(deadlines.get(key)) is not int for key in deadlines)
                or not (
                    deadlines["funding"]
                    < deadlines["selection"]
                    < deadlines["acceptance"]
                    < deadlines["completion"]
                    < deadlines["verification"]
                )
            ):
                raise HTTPException(422, "Rules JSON does not match supported RACE_WIN metadata")
        elif expected_player_name:
            raise HTTPException(
                422, "Expected player name must be committed in the on-chain rules hash"
            )
        address = quest_pda(actor.wallet, body.quest_id, settings.program_id)
        existing = session.scalar(select(Quest).where(Quest.onchain_address == address))
        if existing:
            if (
                existing.creator_id == actor.id
                and existing.stream_id == body.stream_id
                and existing.rules_hash == body.rules_hash
                and existing.title == body.title
                and existing.reward_mint in (None, settings.reward_mint)
                and existing.additional_rules == additional_rules
                and existing.expected_player_name == expected_player_name
            ):
                return {
                    "data": {
                        "id": existing.id,
                        "onchain_address": existing.onchain_address,
                        "status": existing.status,
                    }
                }
            raise HTTPException(409, "Quest ID already registered with different metadata")
        row = Quest(
            stream_id=stream.id,
            creator_id=actor.id,
            creator_wallet=actor.wallet,
            streamer_wallet=streamer.wallet,
            quest_id=body.quest_id,
            onchain_address=address,
            reward_mint=settings.reward_mint,
            rules_hash=body.rules_hash,
            title=body.title,
            additional_rules=additional_rules,
            game_slug="gta5",
            quest_type="RACE_WIN",
            expected_player_name=expected_player_name,
        )
        session.add(row)
        session.commit()
        return {"data": {"id": row.id, "onchain_address": address, "status": row.status}}

    @app.get("/api/v1/quests/{quest_id}")
    def get_quest(quest_id: str, session: Session = Depends(db)):
        row = session.get(Quest, quest_id)
        if row is None:
            raise HTTPException(404, "Quest not found")
        return {
            "data": {
                "id": row.id,
                "onchain_address": row.onchain_address,
                "reward_mint": row.reward_mint,
                "status": row.status,
                "total_base_units": str(row.total_base_units),
                "total_funded_base_units": str(row.total_base_units),
                "stream_id": row.stream_id,
                "title": row.title,
                "additional_rules": row.additional_rules,
                "streamer_wallet": row.streamer_wallet,
                "game_slug": row.game_slug,
                "quest_type": row.quest_type,
                "expected_player_name": row.expected_player_name,
                "voting_round_id": row.voting_round_id,
                "first_funded_at": row.first_funded_at.isoformat() if row.first_funded_at else None,
                "acceptance_deadline": row.acceptance_deadline.isoformat()
                if row.acceptance_deadline
                else None,
                "refund_transition_pending": row.refund_transition_pending,
            }
        }

    @app.post("/api/v1/blockchain/transactions/prepare")
    def prepare(body: PrepareIn, actor: User = Depends(user), session: Session = Depends(db)):
        quest = session.get(Quest, body.quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        row = Intent(
            quest_id=quest.id,
            user_id=actor.id,
            amount=body.amount,
            expires_at=utcnow() + timedelta(minutes=10),
        )
        session.add(row)
        session.commit()
        return {
            "data": {
                "intent_id": row.id,
                "program_id": settings.program_id,
                "quest": quest.onchain_address,
                "contribution": contribution_pda(
                    quest.onchain_address, actor.wallet, settings.program_id
                ),
                "vault": vault_address(quest.onchain_address, settings.reward_mint),
                "mint": settings.reward_mint,
                "amount_base_units": str(row.amount),
                "expires_at": row.expires_at.isoformat(),
            }
        }

    @app.post("/api/v1/blockchain/transactions/reconcile")
    def reconcile(body: ReconcileIn, actor: User = Depends(user), session: Session = Depends(db)):
        intent = session.scalar(select(Intent).where(Intent.id == body.intent_id).with_for_update())
        if intent is None or intent.user_id != actor.id:
            raise HTTPException(404, "Intent not found")
        if intent.signature:
            if intent.signature != body.signature:
                raise HTTPException(409, "Intent already used")
            return {"data": {"status": "finalized", "signature": intent.signature}}
        if intent.expires_at <= utcnow():
            raise HTTPException(409, "Intent expired")
        if session.scalar(select(Contribution.id).where(Contribution.signature == body.signature)):
            raise HTTPException(409, "Transaction already reconciled")
        # Serialize finalized snapshots from independent contributor intents.
        quest = session.scalar(select(Quest).where(Quest.id == intent.quest_id).with_for_update())
        result = asyncio.run(
            verify_funding(
                settings.solana_rpc_url,
                settings.program_id,
                settings.reward_mint,
                body.signature,
                quest,
                actor,
                intent,
            )
        )
        if result is None:
            return {"data": {"status": "pending", "signature": body.signature}}
        (
            slot,
            index,
            chain_total,
            chain_status,
            funding_deadline,
            selection_deadline,
            acceptance_deadline,
            block_time,
        ) = result
        contribution = Contribution(
            quest_id=quest.id,
            user_id=actor.id,
            amount=intent.amount,
            signature=body.signature,
            instruction_index=index,
            slot=slot,
        )
        session.add(contribution)
        if quest.first_funding_slot is None or slot < quest.first_funding_slot:
            quest.first_funding_slot = slot
            quest.first_funded_at = (
                datetime.fromtimestamp(block_time, timezone.utc)
                if block_time is not None
                else utcnow()
            )
        quest.total_base_units = chain_total
        quest.status = chain_status
        quest.funding_deadline = funding_deadline
        quest.selection_deadline = selection_deadline
        quest.acceptance_deadline = acceptance_deadline
        intent.signature = body.signature
        session.add(
            Audit(
                actor_id=actor.id,
                action="funding.finalized",
                detail={"signature": body.signature, "slot": slot},
            )
        )
        stream = session.scalar(
            select(Stream).where(Stream.id == quest.stream_id).with_for_update()
        )
        add_event(
            session,
            stream,
            "quest.funded",
            {
                "quest_id": quest.id,
                "total_base_units": str(chain_total),
                "chain_status": chain_status,
            },
            quest.id,
        )
        session.commit()
        return {"data": {"status": "finalized", "signature": body.signature, "slot": slot}}

    @app.post("/api/v1/quests/{quest_id}/actions/prepare")
    def prepare_quest_action(
        quest_id: str,
        body: ActionIn,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        quest = session.get(Quest, quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        action_preconditions(session, actor, quest, body.action)
        return {
            "data": {
                "action": body.action,
                "program_id": settings.program_id,
                "config": config_address(settings.program_id),
                "quest": quest.onchain_address,
                "authorized_wallet": actor.wallet,
                "acceptance_deadline": quest.acceptance_deadline.isoformat()
                if quest.acceptance_deadline
                else None,
            }
        }

    @app.post("/api/v1/quests/{quest_id}/actions/reconcile")
    def reconcile_quest_action(
        quest_id: str,
        body: ActionReconcileIn,
        action: str,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        quest = session.scalar(select(Quest).where(Quest.id == quest_id).with_for_update())
        if quest is None:
            raise HTTPException(404, "Quest not found")
        prior = session.scalar(select(ChainAction).where(ChainAction.signature == body.signature))
        if prior:
            if prior.quest_id != quest.id or prior.user_id != actor.id or prior.action != action:
                raise HTTPException(409, "Signature was already used for a different action")
            return {
                "data": {
                    "status": "finalized",
                    "signature": prior.signature,
                    "quest_status": quest.status,
                    "slot": prior.slot,
                }
            }
        if session.scalar(select(ChainAction.id).where(ChainAction.signature == body.signature)):
            raise HTTPException(409, "Signature was already reconciled")
        action_preconditions(session, actor, quest, action)
        verified = asyncio.run(
            verify_quest_action(
                settings.solana_rpc_url,
                settings.program_id,
                settings.reward_mint,
                quest,
                actor.wallet,
                action,
                body.signature,
            )
        )
        if verified is None:
            return {"data": {"status": "pending", "signature": body.signature}}
        slot, chain_state = verified
        stream = session.scalar(
            select(Stream).where(Stream.id == quest.stream_id).with_for_update()
        )
        quest.status = chain_state["status"]
        quest.funding_deadline = chain_state["funding_deadline"]
        quest.selection_deadline = chain_state["selection_deadline"]
        quest.acceptance_deadline = chain_state["acceptance_deadline"]
        quest.completion_deadline = chain_state["completion_deadline"]
        quest.verification_deadline = chain_state["verification_deadline"]
        if action == "mark_refundable":
            quest.refund_transition_pending = False
        session.add(
            ChainAction(
                quest_id=quest.id,
                user_id=actor.id,
                action=action,
                signature=body.signature,
                slot=slot,
            )
        )
        session.add(
            Audit(
                actor_id=actor.id,
                action=f"quest.{action}.finalized",
                detail={"signature": body.signature, "slot": slot},
            )
        )
        event_type = {
            "select": "quest.selected",
            "mark_refundable": "quest.refundable",
            "accept": "quest.accepted",
            "reject": "quest.rejected",
        }[action]
        add_event(
            session,
            stream,
            event_type,
            {
                "quest_id": quest.id,
                "status": quest.status,
                "signature": body.signature,
                "slot": slot,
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
            }
        }

    def can_read_private_quest(actor: User, quest: Quest, evidence: Evidence | None = None) -> bool:
        return (
            actor.role == "admin"
            or actor.wallet == quest.streamer_wallet
            or (evidence is not None and actor.id == evidence.uploaded_by)
        )

    @app.post("/api/v1/quests/{quest_id}/evidence")
    async def upload_evidence(
        quest_id: str,
        request: Request,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        quest = session.get(Quest, quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        if actor.wallet != quest.streamer_wallet:
            raise HTTPException(403, "Only the designated streamer can upload quest evidence")
        if quest.game_slug != "gta5" or quest.quest_type != "RACE_WIN":
            raise HTTPException(422, "No verification adapter is enabled for this quest")
        media_type = request.headers.get("content-type", "")
        if media_type.split(";", 1)[0].strip().lower() not in {
            "image/png",
            "image/jpeg",
            "image/webp",
            "video/mp4",
            "video/webm",
        }:
            raise HTTPException(415, "Unsupported evidence media type")
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > settings.max_evidence_video_bytes:
                    raise HTTPException(413, "Evidence exceeds the maximum upload size")
            except ValueError as exc:
                raise HTTPException(400, "Content-Length is invalid") from exc

        capture_started_at = parse_capture_timestamp(
            request.headers.get("x-capture-started-at"), "Capture start"
        )
        capture_ended_at = parse_capture_timestamp(
            request.headers.get("x-capture-ended-at"), "Capture end"
        )
        if capture_ended_at < capture_started_at:
            raise HTTPException(422, "Capture end must be after capture start")
        if (
            capture_ended_at - capture_started_at
        ).total_seconds() > settings.max_evidence_video_seconds:
            raise HTTPException(422, "Capture window exceeds the configured limit")

        initial_state = await get_finalized_quest_state(
            settings.solana_rpc_url, settings.program_id, settings.reward_mint, quest
        )
        if quest.status != "accepted" or initial_state["status"] != "accepted":
            raise HTTPException(409, "Quest must be finalized as accepted before evidence upload")
        if capture_started_at < initial_state["accepted_at"]:
            raise HTTPException(422, "Capture must start after the quest was accepted")
        if capture_ended_at > initial_state["completion_deadline"]:
            raise HTTPException(422, "Capture window is after the on-chain completion deadline")
        if utcnow() >= initial_state["verification_deadline"]:
            raise HTTPException(409, "On-chain verification deadline has passed")

        stored = None
        try:
            stored = await store_stream(request.stream(), media_type, settings)
            if (
                stored.content_type.startswith("image/")
                and stored.size_bytes > settings.max_evidence_image_bytes
            ):
                raise HTTPException(413, "Image exceeds the upload size limit")
            if stored.duration_seconds is not None:
                claimed_capture_seconds = (capture_ended_at - capture_started_at).total_seconds()
                allowed_difference = max(5.0, stored.duration_seconds * 0.15)
                if abs(claimed_capture_seconds - stored.duration_seconds) > allowed_difference:
                    raise HTTPException(
                        422, "Capture timestamps do not match the uploaded video duration"
                    )
            current_state = await get_finalized_quest_state(
                settings.solana_rpc_url, settings.program_id, settings.reward_mint, quest
            )
            if (
                current_state["status"] != "accepted"
                or utcnow() >= current_state["verification_deadline"]
            ):
                raise HTTPException(409, "Quest is no longer accepting evidence")
            locked_quest = session.scalar(
                select(Quest).where(Quest.id == quest.id).with_for_update()
            )
            if locked_quest.status != "accepted":
                raise HTTPException(409, "Quest is no longer accepting evidence")
            if session.scalar(
                select(Evidence.id).where(Evidence.content_hash == stored.content_hash)
            ):
                session.add(
                    Audit(
                        actor_id=actor.id,
                        action="evidence.duplicate_rejected",
                        detail={"quest_id": quest.id, "content_hash": stored.content_hash},
                    )
                )
                session.commit()
                raise HTTPException(409, "This evidence file was already submitted")
            if session.scalar(select(Evidence.id).where(Evidence.quest_id == quest.id)):
                raise HTTPException(409, "Evidence has already been submitted for this quest")
            evidence = Evidence(
                quest_id=quest.id,
                uploaded_by=actor.id,
                storage_key=stored.storage_key,
                content_hash=stored.content_hash,
                content_type=stored.content_type,
                size_bytes=stored.size_bytes,
                duration_seconds=stored.duration_seconds,
                capture_started_at=capture_started_at,
                capture_ended_at=capture_ended_at,
            )
            session.add(evidence)
            session.flush()
            job = VerificationJob(
                quest_id=quest.id,
                evidence_id=evidence.id,
                status="queued",
                result_json={},
                review_deadline=current_state["verification_deadline"],
            )
            session.add(job)
            locked_quest.completion_deadline = current_state["completion_deadline"]
            locked_quest.verification_deadline = current_state["verification_deadline"]
            stream = session.scalar(
                select(Stream).where(Stream.id == quest.stream_id).with_for_update()
            )
            add_event(
                session,
                stream,
                "quest.evidence_submitted",
                {"quest_id": quest.id, "verification_status": "queued"},
                quest.id,
            )
            session.add(
                Audit(
                    actor_id=actor.id,
                    action="evidence.uploaded",
                    detail={
                        "quest_id": quest.id,
                        "evidence_id": evidence.id,
                        "content_hash": stored.content_hash,
                        "size_bytes": stored.size_bytes,
                        "content_type": stored.content_type,
                    },
                )
            )
            session.commit()
            return {
                "data": {
                    "evidence_id": evidence.id,
                    "verification_job_id": job.id,
                    "content_hash": evidence.content_hash,
                    "content_type": evidence.content_type,
                    "size_bytes": evidence.size_bytes,
                    "duration_seconds": evidence.duration_seconds,
                    "status": job.status,
                    "review_deadline": job.review_deadline.isoformat(),
                }
            }
        except EvidenceError as exc:
            if stored is not None:
                stored.path.unlink(missing_ok=True)
            status = (
                413
                if "size limit" in str(exc).lower() or "maximum upload size" in str(exc).lower()
                else 422
            )
            raise HTTPException(status, str(exc)) from exc
        except OCRUnavailable as exc:
            if stored is not None:
                stored.path.unlink(missing_ok=True)
            raise HTTPException(503, str(exc)) from exc
        except IntegrityError as exc:
            session.rollback()
            if stored is not None:
                stored.path.unlink(missing_ok=True)
            raise HTTPException(409, "Evidence or its content hash was already submitted") from exc
        except Exception:
            if stored is not None:
                stored.path.unlink(missing_ok=True)
            raise

    @app.get("/api/v1/quests/{quest_id}/evidence")
    def list_evidence(quest_id: str, actor: User = Depends(user), session: Session = Depends(db)):
        quest = session.get(Quest, quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        rows = session.scalars(select(Evidence).where(Evidence.quest_id == quest.id)).all()
        if not can_read_private_quest(actor, quest) and not any(
            actor.id == row.uploaded_by for row in rows
        ):
            raise HTTPException(
                403, "Evidence access is restricted to the quest streamer and uploader"
            )
        return {
            "data": [
                {
                    "id": row.id,
                    "content_hash": row.content_hash,
                    "content_type": row.content_type,
                    "size_bytes": row.size_bytes,
                    "duration_seconds": row.duration_seconds,
                    "capture_started_at": row.capture_started_at.isoformat(),
                    "capture_ended_at": row.capture_ended_at.isoformat(),
                    "created_at": row.created_at.isoformat(),
                }
                for row in rows
            ]
        }

    @app.get("/api/v1/evidence/{evidence_id}/content")
    def download_evidence(
        evidence_id: str, actor: User = Depends(user), session: Session = Depends(db)
    ):
        row = session.get(Evidence, evidence_id)
        if row is None:
            raise HTTPException(404, "Evidence not found")
        quest = session.get(Quest, row.quest_id)
        if not can_read_private_quest(actor, quest, row):
            raise HTTPException(403, "Evidence access is restricted")
        storage_root = private_storage_root(settings)
        path = (storage_root / row.storage_key).resolve()
        if path.parent != storage_root or not path.is_file():
            raise HTTPException(404, "Evidence object is unavailable")
        suffix = path.suffix.lower()
        return FileResponse(
            path,
            media_type="application/octet-stream",
            filename=f"streamquest-evidence-{row.id}{suffix}",
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )

    @app.get("/api/v1/quests/{quest_id}/verification")
    def get_verification(
        quest_id: str, actor: User = Depends(user), session: Session = Depends(db)
    ):
        quest = session.get(Quest, quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        if not can_read_private_quest(actor, quest) and actor.wallet != settings.verifier_wallet:
            raise HTTPException(403, "Verification details are restricted to the quest streamer")
        job = session.scalar(
            select(VerificationJob)
            .where(VerificationJob.quest_id == quest.id)
            .order_by(VerificationJob.created_at.desc())
        )
        if job is None:
            return {"data": None}
        return {
            "data": {
                "id": job.id,
                "status": job.status,
                "result": job.result_json,
                "additional_rules": quest.additional_rules,
                "confidence": job.confidence,
                "adapter_version": job.adapter_version,
                "engine_version": job.engine_version,
                "review_deadline": job.review_deadline.isoformat(),
                "completed_at": job.completed_at.isoformat() if job.completed_at else None,
                "chain_signature": job.chain_signature,
            }
        }

    @app.post("/api/v1/quests/{quest_id}/verification/review")
    def resolve_verification_review(
        quest_id: str,
        body: VerificationResolveIn,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        require_role(actor, "admin")
        quest = session.get(Quest, quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        job = session.scalar(
            select(VerificationJob).where(VerificationJob.quest_id == quest.id).with_for_update()
        )
        if job is None or job.status != "manual_review":
            raise HTTPException(409, "Quest has no pending manual review")
        if utcnow() >= job.review_deadline:
            raise HTTPException(
                409, "Manual review deadline has passed; use on-chain expiry recovery"
            )
        result = dict(job.result_json)
        result["status"] = body.decision
        result["requires_manual_review"] = False
        result["decision_source"] = "authorized_admin_review"
        result["review"] = {
            "note": body.note,
            "resolved_by": actor.wallet,
            "resolved_at": utcnow().isoformat(),
        }
        job.result_json = result
        job.status = "decision_ready"
        job.resolved_by = actor.id
        job.completed_at = utcnow()
        session.add(
            Audit(
                actor_id=actor.id,
                action="verification.manual_review_resolved",
                detail={"quest_id": quest.id, "job_id": job.id, "decision": body.decision},
            )
        )
        session.commit()
        return {
            "data": {
                "status": job.status,
                "decision": body.decision,
                "review_deadline": job.review_deadline.isoformat(),
            }
        }

    @app.post("/api/v1/quests/{quest_id}/verification/prepare")
    async def prepare_verification(
        quest_id: str, actor: User = Depends(user), session: Session = Depends(db)
    ):
        if not settings.verifier_wallet or actor.wallet != settings.verifier_wallet:
            raise HTTPException(403, "Connected wallet is not the configured verifier")
        quest = session.get(Quest, quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        job = session.scalar(select(VerificationJob).where(VerificationJob.quest_id == quest.id))
        if job is None or job.status != "decision_ready":
            raise HTTPException(409, "No verified decision is ready for on-chain submission")
        decision = job.result_json.get("status")
        if decision not in ("SUCCESS", "FAILURE"):
            raise HTTPException(409, "Verification decision is not eligible for chain submission")
        evidence = session.get(Evidence, job.evidence_id)
        state = await get_finalized_quest_state(
            settings.solana_rpc_url, settings.program_id, settings.reward_mint, quest
        )
        config = await get_finalized_verifier_config(
            settings.solana_rpc_url, settings.program_id, settings.reward_mint
        )
        if state["status"] != "accepted" or utcnow() >= state["verification_deadline"]:
            raise HTTPException(409, "Quest is no longer inside its verification window")
        if (
            state["verifier_wallet"] != actor.wallet
            or config["authorized_verifier"] != actor.wallet
        ):
            raise HTTPException(403, "Wallet is not the finalized on-chain quest verifier")
        if evidence.content_hash != job.result_json.get("evidence_hash"):
            raise HTTPException(409, "Verification result is bound to different evidence")
        instruction_data = (
            SUBMIT_VERIFICATION_DISCRIMINATOR
            + bytes.fromhex(evidence.content_hash)
            + bytes([1 if decision == "SUCCESS" else 0])
        )
        return {
            "data": {
                "program_id": settings.program_id,
                "quest_id": quest.id,
                "quest": quest.onchain_address,
                "config": config_address(settings.program_id),
                "verifier_wallet": actor.wallet,
                "evidence_hash": evidence.content_hash,
                "decision": decision,
                "instruction": {
                    "accounts": [
                        {
                            "pubkey": config_address(settings.program_id),
                            "is_signer": False,
                            "is_writable": False,
                        },
                        {"pubkey": actor.wallet, "is_signer": True, "is_writable": False},
                        {"pubkey": quest.onchain_address, "is_signer": False, "is_writable": True},
                    ],
                    "data_base64": base64.b64encode(instruction_data).decode(),
                },
            }
        }

    @app.post("/api/v1/quests/{quest_id}/verification/reconcile")
    def reconcile_verification(
        quest_id: str,
        body: VerificationReconcileIn,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        if not settings.verifier_wallet or actor.wallet != settings.verifier_wallet:
            raise HTTPException(403, "Connected wallet is not the configured verifier")
        job = session.scalar(
            select(VerificationJob).where(VerificationJob.quest_id == quest_id).with_for_update()
        )
        quest = session.scalar(select(Quest).where(Quest.id == quest_id).with_for_update())
        if quest is None or job is None:
            raise HTTPException(404, "Quest verification not found")
        if job.chain_signature:
            if job.chain_signature != body.signature:
                raise HTTPException(409, "A different chain result was already reconciled")
            return {
                "data": {
                    "status": "finalized",
                    "signature": body.signature,
                    "quest_status": quest.status,
                }
            }
        if session.scalar(
            select(VerificationJob.id).where(VerificationJob.chain_signature == body.signature)
        ):
            raise HTTPException(409, "Signature was already reconciled")
        if job.status != "decision_ready":
            raise HTTPException(409, "Verification decision is not ready for reconciliation")
        decision = job.result_json.get("status")
        if decision not in ("SUCCESS", "FAILURE"):
            raise HTTPException(409, "Verification decision is invalid")
        evidence = session.get(Evidence, job.evidence_id)
        verified = asyncio.run(
            verify_verification_action(
                settings.solana_rpc_url,
                settings.program_id,
                settings.reward_mint,
                quest,
                actor.wallet,
                evidence.content_hash,
                decision == "SUCCESS",
                body.signature,
            )
        )
        if verified is None:
            return {"data": {"status": "pending", "signature": body.signature}}
        slot, chain_state = verified
        stream = session.scalar(
            select(Stream).where(Stream.id == quest.stream_id).with_for_update()
        )
        quest.status = chain_state["status"]
        quest.completion_deadline = chain_state["completion_deadline"]
        quest.verification_deadline = chain_state["verification_deadline"]
        job.status = "completed"
        job.chain_signature = body.signature
        job.completed_at = utcnow()
        add_event(
            session,
            stream,
            "quest.verification_decided",
            {
                "quest_id": quest.id,
                "status": quest.status,
                "signature": body.signature,
                "slot": slot,
            },
            quest.id,
        )
        session.add(
            Audit(
                actor_id=actor.id,
                action=f"quest.verification_{decision.lower()}.finalized",
                detail={
                    "quest_id": quest.id,
                    "job_id": job.id,
                    "signature": body.signature,
                    "slot": slot,
                },
            )
        )
        session.commit()
        return {
            "data": {
                "status": "finalized",
                "signature": body.signature,
                "quest_status": quest.status,
                "slot": slot,
            }
        }

    @app.post("/api/v1/quests/{quest_id}/verification/expire/prepare")
    async def prepare_verification_expiry(
        quest_id: str, actor: User = Depends(user), session: Session = Depends(db)
    ):
        quest = session.get(Quest, quest_id)
        if quest is None:
            raise HTTPException(404, "Quest not found")
        job = session.scalar(select(VerificationJob).where(VerificationJob.quest_id == quest.id))
        if job is None or job.status != "manual_review":
            raise HTTPException(409, "Quest has no unresolved manual-review job")
        state = await get_finalized_quest_state(
            settings.solana_rpc_url, settings.program_id, settings.reward_mint, quest
        )
        if state["status"] != "accepted" or utcnow() < state["verification_deadline"]:
            raise HTTPException(409, "On-chain verification deadline has not expired")
        return {
            "data": {
                "program_id": settings.program_id,
                "quest": quest.onchain_address,
                "instruction": {
                    "accounts": [
                        {"pubkey": quest.onchain_address, "is_signer": False, "is_writable": True}
                    ],
                    "data_base64": base64.b64encode(EXPIRE_QUEST_DISCRIMINATOR).decode(),
                },
                "review_deadline": job.review_deadline.isoformat(),
            }
        }

    @app.post("/api/v1/quests/{quest_id}/verification/expire/reconcile")
    def reconcile_verification_expiry(
        quest_id: str,
        body: VerificationReconcileIn,
        actor: User = Depends(user),
        session: Session = Depends(db),
    ):
        job = session.scalar(
            select(VerificationJob).where(VerificationJob.quest_id == quest_id).with_for_update()
        )
        quest = session.scalar(select(Quest).where(Quest.id == quest_id).with_for_update())
        if quest is None or job is None:
            raise HTTPException(404, "Quest verification not found")
        if job.chain_signature:
            if job.chain_signature != body.signature:
                raise HTTPException(409, "A different chain result was already reconciled")
            return {
                "data": {
                    "status": "finalized",
                    "signature": body.signature,
                    "quest_status": quest.status,
                }
            }
        if job.status != "manual_review" or utcnow() < job.review_deadline:
            raise HTTPException(409, "Manual review has not timed out")
        verified = asyncio.run(
            verify_verification_expiry(
                settings.solana_rpc_url,
                settings.program_id,
                settings.reward_mint,
                quest,
                body.signature,
            )
        )
        if verified is None:
            return {"data": {"status": "pending", "signature": body.signature}}
        slot, chain_state = verified
        if session.scalar(
            select(VerificationJob.id).where(VerificationJob.chain_signature == body.signature)
        ):
            raise HTTPException(409, "Signature was already reconciled")
        stream = session.scalar(
            select(Stream).where(Stream.id == quest.stream_id).with_for_update()
        )
        quest.status = chain_state["status"]
        quest.completion_deadline = chain_state["completion_deadline"]
        quest.verification_deadline = chain_state["verification_deadline"]
        job.status = "timed_out"
        job.chain_signature = body.signature
        job.completed_at = utcnow()
        add_event(
            session,
            stream,
            "quest.verification_timed_out",
            {
                "quest_id": quest.id,
                "status": quest.status,
                "signature": body.signature,
                "slot": slot,
            },
            quest.id,
        )
        session.add(
            Audit(
                actor_id=actor.id,
                action="quest.verification_timeout_expired",
                detail={
                    "quest_id": quest.id,
                    "job_id": job.id,
                    "signature": body.signature,
                    "slot": slot,
                },
            )
        )
        session.commit()
        return {
            "data": {
                "status": "finalized",
                "signature": body.signature,
                "quest_status": quest.status,
                "slot": slot,
            }
        }

    @app.websocket("/ws/streams/{stream_id}")
    async def stream_events(websocket: WebSocket, stream_id: str, since_version: int = 0):
        if since_version < 0:
            await websocket.close(code=1008)
            return
        with Session(engine) as session:
            if session.get(Stream, stream_id) is None:
                await websocket.close(code=4404)
                return
        await websocket.accept()
        version = since_version
        try:
            while True:
                with Session(engine) as session:
                    rows = session.scalars(
                        select(RoomEvent)
                        .where(RoomEvent.stream_id == stream_id, RoomEvent.version > version)
                        .order_by(RoomEvent.version)
                        .limit(100)
                    ).all()
                    for event in rows:
                        await websocket.send_json(
                            {
                                "type": event.event_type,
                                "event_id": event.id,
                                "stream_id": event.stream_id,
                                "quest_id": event.quest_id,
                                "version": event.version,
                                "data": event.data,
                                "timestamp": event.created_at.isoformat(),
                            }
                        )
                        version = event.version
                await asyncio.sleep(0.5)
        except WebSocketDisconnect:
            return

    register_settlement_routes(app, settings, db, user, add_event)
    register_broadcast_challenge_routes(app, db, user, settings.reward_asset, settings.session_cookie)
    return app


app = None  # Use `uvicorn app.main:create_app --factory` after setting environment variables.
