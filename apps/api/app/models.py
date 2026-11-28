from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Boolean,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow():
    return datetime.now(timezone.utc)


def uid():
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    wallet: Mapped[str] = mapped_column(String(44), unique=True)
    role: Mapped[str] = mapped_column(String(16), default="viewer")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (CheckConstraint("role IN ('viewer','streamer','admin')"),)


class Nonce(Base):
    __tablename__ = "auth_nonces"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    wallet: Mapped[str] = mapped_column(String(44), index=True)
    challenge: Mapped[str] = mapped_column(String(512), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LoginSession(Base):
    __tablename__ = "login_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Stream(Base):
    __tablename__ = "streams"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    streamer_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(120))
    game_slug: Mapped[str] = mapped_column(String(24), default="gta5", server_default="gta5")
    video_provider: Mapped[str | None] = mapped_column(String(10))
    video_id: Mapped[str | None] = mapped_column(String(25))
    status: Mapped[str] = mapped_column(String(16), default="draft")
    version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (
        CheckConstraint("status IN ('draft','live','ended')"),
        CheckConstraint(
            "(video_provider IS NULL AND video_id IS NULL) OR "
            "(video_provider IS NOT NULL AND video_provider IN ('twitch', 'youtube') AND video_id IS NOT NULL)",
            name="ck_streams_video_source",
        ),
        Index("ix_streams_game_status_created", "game_slug", "status", "created_at", "id"),
        Index(
            "uq_streams_open_per_game", "streamer_id", "game_slug", unique=True,
            postgresql_where=text("status = 'live' AND video_id IS NOT NULL"),
        ),
    )


class BroadcastChallenge(Base):
    __tablename__ = "broadcast_challenges"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    stream_id: Mapped[str] = mapped_column(ForeignKey("streams.id"), index=True)
    creator_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(120))
    rules: Mapped[str | None] = mapped_column(String(320))
    suggested_amount_base_units: Mapped[int | None] = mapped_column(BigInteger)
    suggested_reward_asset: Mapped[str] = mapped_column(String(5), server_default="SQUSD")
    selected: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    decision: Mapped[str | None] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (
        UniqueConstraint("stream_id", "id", name="uq_broadcast_challenge_room_id"),
        CheckConstraint(
            "suggested_amount_base_units IS NULL OR suggested_amount_base_units > 0",
            name="ck_broadcast_challenge_suggested_amount",
        ),
        CheckConstraint(
            "suggested_reward_asset IN ('SQUSD', 'SOL')",
            name="ck_broadcast_challenge_reward_asset",
        ),
        CheckConstraint(
            "decision IS NULL OR (selected AND decision IN ('accepted', 'declined'))",
            name="ck_broadcast_challenge_decision",
        ),
        Index(
            "uq_broadcast_challenge_pick", "stream_id", unique=True,
            postgresql_where=text("selected"),
        ),
    )


class BroadcastChallengeVote(Base):
    __tablename__ = "broadcast_challenge_votes"
    stream_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    challenge_id: Mapped[str] = mapped_column(String(36), index=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["stream_id", "challenge_id"],
            ["broadcast_challenges.stream_id", "broadcast_challenges.id"],
            name="fk_broadcast_challenge_vote_room",
        ),
    )


class Quest(Base):
    __tablename__ = "quests"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    stream_id: Mapped[str] = mapped_column(ForeignKey("streams.id"))
    creator_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    creator_wallet: Mapped[str] = mapped_column(String(44))
    streamer_wallet: Mapped[str] = mapped_column(String(44))
    quest_id: Mapped[int] = mapped_column(BigInteger)
    onchain_address: Mapped[str] = mapped_column(String(44), unique=True)
    reward_mint: Mapped[str | None] = mapped_column(String(44))
    rules_hash: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(120))
    additional_rules: Mapped[str | None] = mapped_column(String(320))
    status: Mapped[str] = mapped_column(String(16), default="draft")
    total_base_units: Mapped[int] = mapped_column(BigInteger, default=0)
    voting_round_id: Mapped[str | None] = mapped_column(
        ForeignKey("voting_rounds.id", use_alter=True, name="fk_quests_voting_round_id")
    )
    first_funded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_funding_slot: Mapped[int | None] = mapped_column(BigInteger)
    funding_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    selection_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acceptance_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refund_transition_pending: Mapped[bool] = mapped_column(Boolean, default=False)
    game_slug: Mapped[str] = mapped_column(String(24), default="gta5")
    quest_type: Mapped[str] = mapped_column(String(32), default="RACE_WIN")
    expected_player_name: Mapped[str | None] = mapped_column(String(32))
    completion_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (
        UniqueConstraint("creator_wallet", "quest_id"),
        UniqueConstraint("id", "stream_id", name="uq_quests_id_stream_id"),
        CheckConstraint("quest_id >= 0 AND total_base_units >= 0"),
        CheckConstraint(
            "status IN ('draft','created','funded','selected','accepted','verified_success','refundable','paid','refunded')"
        ),
        CheckConstraint("length(rules_hash) = 64"),
        CheckConstraint("game_slug = 'gta5' AND quest_type = 'RACE_WIN'"),
    )


class VotingRound(Base):
    __tablename__ = "voting_rounds"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    stream_id: Mapped[str] = mapped_column(ForeignKey("streams.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="open")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    winning_quest_id: Mapped[str | None] = mapped_column(ForeignKey("quests.id"))
    version: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (
        UniqueConstraint("id", "stream_id", name="uq_voting_rounds_id_stream_id"),
        CheckConstraint("status IN ('open','closed','empty')", name="ck_voting_rounds_status"),
        Index(
            "uq_voting_rounds_open_stream",
            "stream_id",
            unique=True,
            postgresql_where=(status == "open"),
        ),
    )


class Vote(Base):
    __tablename__ = "votes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    voting_round_id: Mapped[str] = mapped_column(String(36))
    stream_id: Mapped[str] = mapped_column(String(36))
    quest_id: Mapped[str] = mapped_column(String(36))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (
        UniqueConstraint("voting_round_id", "user_id", name="uq_votes_round_user"),
        ForeignKeyConstraint(
            ["voting_round_id", "stream_id"],
            ["voting_rounds.id", "voting_rounds.stream_id"],
            name="fk_votes_round_stream",
        ),
        ForeignKeyConstraint(
            ["quest_id", "stream_id"],
            ["quests.id", "quests.stream_id"],
            name="fk_votes_quest_stream",
        ),
    )


class RoomEvent(Base):
    __tablename__ = "room_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    stream_id: Mapped[str] = mapped_column(ForeignKey("streams.id"), index=True)
    quest_id: Mapped[str | None] = mapped_column(ForeignKey("quests.id"))
    version: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(48))
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (
        UniqueConstraint("stream_id", "version", name="uq_room_events_stream_version"),
    )


class ChainAction(Base):
    __tablename__ = "chain_actions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    quest_id: Mapped[str] = mapped_column(ForeignKey("quests.id"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(24))
    signature: Mapped[str] = mapped_column(String(88), unique=True)
    slot: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Evidence(Base):
    __tablename__ = "evidence"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    quest_id: Mapped[str] = mapped_column(ForeignKey("quests.id"), index=True)
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    storage_key: Mapped[str] = mapped_column(String(80), unique=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)
    content_type: Mapped[str] = mapped_column(String(48))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    capture_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    capture_ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (
        CheckConstraint("size_bytes > 0"),
        CheckConstraint("length(content_hash) = 64"),
        UniqueConstraint("quest_id", name="uq_evidence_one_package_per_quest"),
    )


class VerificationJob(Base):
    __tablename__ = "verification_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    quest_id: Mapped[str] = mapped_column(ForeignKey("quests.id"), index=True)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence.id"), unique=True)
    status: Mapped[str] = mapped_column(String(24), default="queued")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[float | None] = mapped_column(Float)
    adapter_version: Mapped[str] = mapped_column(String(32), default="gta5-race-win-v1")
    engine_version: Mapped[str] = mapped_column(String(32), default="tesseract-tsv-v1")
    review_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    chain_signature: Mapped[str | None] = mapped_column(String(88), unique=True)
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued','processing','manual_review','decision_ready','completed','timed_out','error')",
            name="ck_verification_jobs_status",
        ),
        CheckConstraint("attempts >= 0"),
        CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 100)"),
    )


class Intent(Base):
    __tablename__ = "funding_intents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    quest_id: Mapped[str] = mapped_column(ForeignKey("quests.id"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[int] = mapped_column(BigInteger)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    signature: Mapped[str | None] = mapped_column(String(88), unique=True)
    __table_args__ = (CheckConstraint("amount > 0"),)


class Contribution(Base):
    __tablename__ = "contributions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    quest_id: Mapped[str] = mapped_column(ForeignKey("quests.id"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[int] = mapped_column(BigInteger)
    signature: Mapped[str] = mapped_column(String(88))
    instruction_index: Mapped[int] = mapped_column(Integer)
    slot: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (
        UniqueConstraint("signature", "instruction_index"),
        CheckConstraint("amount > 0"),
    )


class Audit(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(64))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
