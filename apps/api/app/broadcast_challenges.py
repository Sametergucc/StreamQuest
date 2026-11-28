from collections.abc import Callable, Iterator
from typing import Literal
from uuid import UUID

from fastapi import Cookie, Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth import current_user
from app.models import BroadcastChallenge, BroadcastChallengeVote, Stream, User

MAX_PROPOSALS = 50


class ProposalIn(BaseModel):
    id: UUID
    title: str = Field(min_length=1, max_length=120)
    rules: str | None = Field(default=None, max_length=320)
    suggested_amount_base_units: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,18}$")
    suggested_reward_asset: Literal["SQUSD", "SOL"] | None = None


class BallotIn(BaseModel):
    challenge_id: UUID


class DecisionIn(BallotIn):
    decision: Literal["accepted", "declined"]


def proposals(session: Session, stream_id: str) -> list[tuple[BroadcastChallenge, int]]:
    count = func.count(BroadcastChallengeVote.user_id)
    return [
        (challenge, votes)
        for challenge, votes in session.execute(
            select(BroadcastChallenge, count)
            .outerjoin(BroadcastChallengeVote, BroadcastChallengeVote.challenge_id == BroadcastChallenge.id)
            .where(BroadcastChallenge.stream_id == stream_id)
            .group_by(BroadcastChallenge.id)
            .order_by(count.desc(), BroadcastChallenge.created_at, BroadcastChallenge.id)
        )
    ]


def register_broadcast_challenge_routes(
    app: FastAPI,
    db: Callable[..., Iterator[Session]],
    user: Callable[..., User],
    reward_asset: Literal["SQUSD", "SOL"],
    session_cookie: str,
):
    path = "/api/v1/streams/{stream_id}/community-challenges"

    def challenge_state(session: Session, stream: Stream, actor: User | None):
        entries = proposals(session, stream.id)
        ballot = session.get(BroadcastChallengeVote, (stream.id, actor.id)) if actor else None
        selected = next((challenge for challenge, _ in entries if challenge.selected), None)
        return {"data": {
            "proposals": [
                {
                    "id": challenge.id,
                    "title": challenge.title,
                    "rules": challenge.rules,
                    "suggested_amount_base_units": str(challenge.suggested_amount_base_units)
                        if challenge.suggested_amount_base_units is not None else None,
                    "suggested_reward_asset": challenge.suggested_reward_asset,
                    "vote_count": count,
                }
                for challenge, count in entries
            ],
            "reward_asset": reward_asset,
            "selected_id": selected.id if selected else None,
            "decision": selected.decision if selected else None,
            "my_vote": ballot.challenge_id if ballot else None,
            "my_wallet": actor.wallet if actor else None,
            "accepting": stream.status == "live" and selected is None,
        }}

    def room(session: Session, stream_id: str, *, lock: bool = False) -> Stream:
        query = select(Stream).where(Stream.id == stream_id)
        stream = session.scalar(query.with_for_update() if lock else query)
        if stream is None:
            raise HTTPException(404, "Broadcast room not found.")
        if stream.game_slug == "gta5" or stream.video_id is None:
            raise HTTPException(409, "This room does not use community proposals.")
        return stream

    def require_open(session: Session, stream: Stream):
        selected = session.scalar(select(BroadcastChallenge.id).where(
            BroadcastChallenge.stream_id == stream.id, BroadcastChallenge.selected
        ))
        if stream.status != "live" or selected:
            raise HTTPException(409, "Community proposals and voting have closed.")

    @app.get(path)
    def get_state(
        stream_id: str,
        session: Session = Depends(db),
        sq_session: str | None = Cookie(default=None, alias=session_cookie),
    ):
        stream = room(session, stream_id)
        actor = None
        if sq_session:
            try:
                actor = current_user(session, sq_session)
            except HTTPException as exc:
                if exc.status_code != 401:
                    raise
        return challenge_state(session, stream, actor)

    @app.post(path)
    def propose(
        stream_id: str, body: ProposalIn, actor: User = Depends(user), session: Session = Depends(db)
    ):
        stream = room(session, stream_id, lock=True)
        if actor.id == stream.streamer_id:
            raise HTTPException(403, "Viewers propose challenges for this room.")
        title = body.title.strip()
        rules = (body.rules or "").strip() or None
        amount = int(body.suggested_amount_base_units) if body.suggested_amount_base_units else None
        proposal_asset = (body.suggested_reward_asset or "SQUSD") if amount else reward_asset
        if not title:
            raise HTTPException(422, "Enter a challenge title.")
        if rules and "\x00" in rules:
            raise HTTPException(422, "Challenge rules contain an invalid character.")
        if amount is not None and amount > 2**63 - 1:
            raise HTTPException(422, "The suggested reward exceeds the supported amount.")
        existing = session.get(BroadcastChallenge, str(body.id))
        if existing:
            if (
                existing.stream_id, existing.creator_id, existing.title,
                existing.rules, existing.suggested_amount_base_units,
                existing.suggested_reward_asset if amount else proposal_asset,
            ) != (
                stream.id, actor.id, title, rules, amount, proposal_asset,
            ):
                raise HTTPException(409, "This proposal ID is already in use.")
            return challenge_state(session, stream, actor)
        if proposal_asset != reward_asset:
            raise HTTPException(409, "The reward asset changed. Reload before proposing a reward.")
        require_open(session, stream)
        count = session.scalar(
            select(func.count(BroadcastChallenge.id)).where(BroadcastChallenge.stream_id == stream.id)
        )
        if count is not None and count >= MAX_PROPOSALS:
            raise HTTPException(409, "This room has reached its proposal limit.")
        created = session.scalar(
            insert(BroadcastChallenge)
            .values(
                id=str(body.id), stream_id=stream.id, creator_id=actor.id, title=title,
                rules=rules, suggested_amount_base_units=amount, suggested_reward_asset=proposal_asset,
            )
            .on_conflict_do_nothing(index_elements=[BroadcastChallenge.id])
            .returning(BroadcastChallenge.id)
        )
        if created is None:
            raise HTTPException(409, "This proposal ID is already in use.")
        session.commit()
        return challenge_state(session, stream, actor)

    @app.post(path + "/vote")
    def vote(
        stream_id: str, body: BallotIn, actor: User = Depends(user), session: Session = Depends(db)
    ):
        stream = room(session, stream_id, lock=True)
        if actor.id == stream.streamer_id:
            raise HTTPException(403, "Viewers vote on challenges for this room.")
        require_open(session, stream)
        challenge = session.get(BroadcastChallenge, str(body.challenge_id))
        if challenge is None or challenge.stream_id != stream.id:
            raise HTTPException(404, "Challenge not found in this room.")
        ballot = session.get(BroadcastChallengeVote, (stream.id, actor.id))
        if ballot is None:
            session.add(BroadcastChallengeVote(stream_id=stream.id, user_id=actor.id, challenge_id=challenge.id))
        else:
            ballot.challenge_id = challenge.id
        session.commit()
        return challenge_state(session, stream, actor)

    @app.post(path + "/finish")
    def finish(stream_id: str, actor: User = Depends(user), session: Session = Depends(db)):
        stream = room(session, stream_id, lock=True)
        if actor.id != stream.streamer_id:
            raise HTTPException(403, "Only the room creator can close the community vote.")
        entries = proposals(session, stream.id)
        if any(challenge.selected for challenge, _ in entries):
            return challenge_state(session, stream, actor)
        require_open(session, stream)
        if not entries or entries[0][1] == 0:
            raise HTTPException(409, "The community needs to cast a vote first.")
        entries[0][0].selected = True
        session.commit()
        return challenge_state(session, stream, actor)

    @app.post(path + "/decision")
    def decide(
        stream_id: str, body: DecisionIn, actor: User = Depends(user), session: Session = Depends(db)
    ):
        stream = room(session, stream_id, lock=True)
        if actor.id != stream.streamer_id:
            raise HTTPException(403, "Only the room creator can decide on the community pick.")
        challenge = session.get(BroadcastChallenge, str(body.challenge_id))
        if challenge is None or challenge.stream_id != stream.id:
            raise HTTPException(404, "Challenge not found in this room.")
        if not challenge.selected:
            raise HTTPException(409, "Close voting to confirm the community pick first.")
        if challenge.decision == body.decision:
            return challenge_state(session, stream, actor)
        if challenge.decision is not None:
            raise HTTPException(409, "This challenge already has a streamer decision.")
        if stream.status != "live":
            raise HTTPException(409, "This broadcast room is closed.")
        challenge.decision = body.decision
        session.commit()
        return challenge_state(session, stream, actor)
