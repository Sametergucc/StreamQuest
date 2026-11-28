# PostgreSQL schema plan and implemented foundation

Use UUID primary keys, UTC `timestamptz`, `created_at`/`updated_at` where mutable, restrictive foreign keys, enums or checks for status, and Alembic migrations. Financial projections are reconciled from final Solana accounts/transactions and never authoritative over chain custody.

Phase 2 migration `0001_foundation` creates `users`, `auth_nonces`, `login_sessions`, `streams`, `quests`, `funding_intents`, `contributions` and `audit_logs`. It is a frozen schema snapshot; do not make it inspect current ORM metadata. Phase 4 migration `0002_community` adds `voting_rounds`, `votes`, `room_events`, and `chain_actions`, plus stream versioning, quest-round membership, reconciled deadlines, first funding time, and the non-financial `refund_transition_pending` intent. Follow-up migration `0003_funding_slot` stores the finalized slot for the first funding transaction so equal vote/reward totals have a deterministic earliest-funded tie-break. Phase 5 migration `0004_verification` adds the supported `gta5/RACE_WIN` metadata, expected player name, completion/verification deadlines, private `evidence` records and `verification_jobs`. IDs remain UUID-formatted strings; native PostgreSQL UUID columns and the remaining entities in the ERD are future work. The migrations enforce wallet/challenge/signature uniqueness, foreign keys, positive integer funding, valid roles/statuses, a single open round per stream, one vote per wallet/round, one evidence package per quest, globally unique evidence hashes and same-stream round/quest relationships. The full migration chain through `0004_verification` was downgraded to base and freshly upgraded on PostgreSQL 18.

Migration `0005_game_streams` adds the game category and optional provider/identifier pair to streams. Existing rows inherit `gta5` with their existing status and no provider. A partial unique PostgreSQL index enforces one open video room per creator per game, including concurrent requests.

Migration `0006_broadcast_challenges` adds community proposals and room-scoped ballots for other game broadcasts. The ballot key binds each user to one vote per room. A composite foreign key prevents cross-room votes and a partial unique index allows a single confirmed pick.

Migration `0007_broadcast_decisions` adds an optional accepted or declined decision to selected proposals. An existing confirmed pick starts with a pending decision.

```mermaid
erDiagram
  users ||--o| streamer_profiles : owns
  users ||--o{ votes : casts
  users ||--o{ contributions : funds
  users ||--o{ quests : creates
  streamer_profiles ||--o{ stream_sessions : broadcasts
  games ||--o{ stream_sessions : played_in
  stream_sessions ||--o{ voting_rounds : hosts
  stream_sessions ||--o{ quests : contains
  voting_rounds ||--o{ quests : considers
  voting_rounds ||--o{ votes : contains
  quests ||--o{ contributions : receives
  quests ||--o| evidence : documents
  evidence ||--o| verification_jobs : processed_by
  quests ||--o{ transactions : settles
  quests ||--o{ disputes : concerns
  users ||--o{ notifications : receives
```

## Core columns and constraints

- `streams(id, streamer_id FK, title, status, version)`; `version` increments with every committed public room event.

- `users(id, wallet_address UNIQUE, username, role, created_at, updated_at)`; never infer admin role from a request body.
- `streamer_profiles(id, user_id UNIQUE FK, display_name, biography, platform, channel_url, game_preferences, created_at)`.
- `games(id, slug UNIQUE, name, adapter_version, supported, created_at)`; GTA VI stays `supported=false`.
- `stream_sessions(id, streamer_id FK, game_id FK, platform, external_stream_id, stream_url, status, started_at, ended_at)`; partial unique index for one live session per streamer if product policy requires it.
- `voting_rounds(id, stream_id FK, status, started_at, ends_at, winning_quest_id nullable FK)`; one open round per stream via partial unique index.
- `quests(id, onchain_address UNIQUE, creator_id FK, stream_id FK, voting_round_id FK, title, rules_hash, game_slug, quest_type, expected_player_name nullable, status, total_base_units BIGINT, first_funded_at, first_funding_slot, funding_deadline, selection_deadline, acceptance_deadline, completion_deadline, verification_deadline, refund_transition_pending)`; current implementation keeps the chain status in `status`, with a separate boolean intent for loser refunds until the signed coordinator transaction is reconciled.
- `votes(id, voting_round_id FK, stream_id, quest_id FK, user_id FK, created_at, updated_at, UNIQUE(voting_round_id,user_id))`; composite foreign keys ensure round and quest belong to the same stream.
- `room_events(id, stream_id FK, quest_id nullable FK, version, event_type, data, created_at, UNIQUE(stream_id,version))`; committed in the same database transaction as the state change and replayed to WebSocket clients by version.
- `chain_actions(id, quest_id FK, user_id FK, action, signature UNIQUE, slot, created_at)`; records finalized signed select/refund/accept/reject instructions after RPC verification.
- `contributions(id, quest_id FK, contributor_id FK, amount_base_units BIGINT, transaction_signature, instruction_index, status, refunded, created_at, UNIQUE(transaction_signature,instruction_index))`; repeated deposits by one wallet remain distinct events.
- `evidence(id, quest_id FK UNIQUE, uploaded_by FK, storage_key, content_hash UNIQUE, content_type, size_bytes, duration_seconds, capture_started_at, capture_ended_at, created_at)`; one evidence package per quest and global hash uniqueness to reject exact reuse. Storage keys are random and never returned in API responses.
- `verification_jobs(id, quest_id FK, evidence_id UNIQUE FK, status, attempts, result_json, confidence nullable, adapter_version, engine_version, review_deadline, created_at, started_at, completed_at, resolved_by nullable FK, chain_signature nullable UNIQUE)`; raw OCR observations are private, and confidence is an uncalibrated observed Tesseract score until real fixture calibration.
- `transactions(id, quest_id FK, wallet_address, signature UNIQUE, transaction_type, confirmation_status, submitted_at, confirmed_at, finalized_at)`; include cluster/program/mint/amount and observed slot in migration.
- `disputes(id, quest_id FK, submitted_by FK, reason, status, resolution, created_at, resolved_at)` is future-gated until dispute guarantees exist.
- `audit_logs(id, actor_id FK nullable, action, resource_type, resource_id, metadata, created_at)` and `notifications(id, user_id FK, type, message, read_at, created_at)`; notifications are P1.

Round close uses one database transaction, locks the stream and round, verifies the deadline, computes the winner from vote counts and reconciled finalized funding, records loser refund intents without changing their chain status, and appends a durable room event. Coordinator actions are constrained to the closed round winner and its losers; streamer actions are allowed only for the finalized on-chain selected winner and designated streamer wallet. Phase 5 workers claim jobs with `FOR UPDATE SKIP LOCKED`; OCR decisions stay off chain until an authorized verifier's finalized `submit_verification` instruction is reconciled. Admin review can prepare a decision but cannot sign or alter escrow. Review timeout only enables refund after a finalized permissionless `expire_quest` updates the Quest account to refundable. The Anchor program itself does not know stream or round identity, so a coordinator can still bypass the API and select/refund another quest; this remains a trust assumption. Do not expose private storage paths or evidence metadata in public events.
