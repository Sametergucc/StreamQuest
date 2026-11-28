# StreamQuest — Project Master Plan

**Status:** Phases 0–6 complete. Phase 7 is approved and remains open for timed spoken presentation and browser-extension signing acceptance. The local application is running. Actual Devnet executable/hash verification, SQUSD/bootstrap, success payout and two individual refunds passed independent finalized-RPC review. Prior local release regression: 73 API tests, eight contract scenarios and six finalized chain/API scenarios. **Updated:** 2026-11-28.

**Earlier work order, superseded after funding:** Devnet work was deferred at the user's request after faucet rate limits. The presentation package was prepared independently in [docs/PITCH.md](docs/PITCH.md). The later funding report resumed the same approved phase; an actual timed rehearsal remains pending.

**Later update:** Deployment recovery and real SQUSD bootstrap passed. Preserve journals, keys and the final-attempt marker. The successful deployment consumed the original buffer. Do not redeploy or upload again. The local application was launched independently and checked in the browser. The [local runtime instructions](docs/LOCAL_APP.md) describe the persistent setup.

## 1. Vision and executive summary

The user-requested room redesign adapts the supplied Orbit carousel to the existing stream, quest, vote, and result flows. The local room passed responsive browser checks and frontend build checks. See [the design system](docs/DESIGN_SYSTEM.md).

The welcome page at `/` leads to the interactive game gallery at `/enter`. GTA VI is featured first. Each game has a broadcast directory for viewers and a wallet-authenticated room publishing flow. The GTA V quest workflow runs inside its published broadcasts. Old `/room` links redirect to the gallery. In the local preview, the first valid room can activate creator access for the signed-in wallet. Devnet streamer access is assigned by the operator.

Each game directory includes three Twitch channels checked against that game's public Twitch category. The official player opens on demand, and the category link shows current live listings. StreamQuest rooms appear in their own list and provide challenge participation.

The game gallery uses a pointer-reactive Kinetic Grid backdrop with a static reduced-motion treatment. Broadcast rooms put challenge controls inside a movable, resizable white glass video panel in inline and fullscreen viewing. Viewers create and vote on challenges from the panel. The room owner manages voting and accepts or declines the community choice. GTA V race quests use the deployment's configured reward asset and require manual review for additional conditions. Other games use community proposals with optional rules, suggested amounts in the configured reward unit, and one changeable wallet vote per room.

The SOL reward option wraps test-network SOL into SPL escrow. The separately approved Devnet SOL program and configuration are finalized. Independent Devnet reads verified a 0.002 SOL payout, redemption to native SOL and two 0.001 SOL refunds. The separate local frontend serves the recorded room on port 3001. The previous Devnet program remains bound to SQUSD. See ADR-030 and [the SOL deployment](docs/DEVNET_SOL.md).

The welcome page uses the supplied StreamQuest wordmark and white Liquid Glass controls. The StreamQuest fullscreen action keeps the challenge panel and wallet selection available over Twitch and YouTube video.

The home page transitions into a dusk sky behind “How a quest works.” A vertical line advances with scrolling and highlights each of the three glass cards. Desktop cards alternate around the line and mobile cards sit beside it. Reduced-motion users get a static sky and fully visible content.

The requested Vercel deployment serves the discovery frontend as a public Preview while the SOL Devnet API remains on the local machine. Anonymous visitors can open the welcome page, game gallery and Twitch channels. The discovery build keeps room publication, voting and challenge funding out of the interface until a public backend is configured. [StreamQuest Vercel Preview](https://streamquest-discovery-llkzpvkso-sameterguccs-projects.vercel.app)

**Don't just watch. Control the game.** StreamQuest lets viewers propose approved gameplay challenges, fund their rewards in a Solana escrow, vote on the next challenge, and watch a streamer attempt it. A trusted, AI-assisted verifier examines gameplay evidence; the program pays the streamer on verified success or permits each contributor to claim a refund on failure, rejection, cancellation, or expiry. The first working path is GTA V `RACE_WIN` with valueless SQUSD on a local validator and then Devnet.

The problem is that chat requests and ordinary donations cannot guarantee conditional settlement or show how a community chose a challenge. The solution combines off-chain voting and stream coordination with on-chain custody and deterministic payment rules. Viewers gain agency and transparency; streamers gain a structured reward flow. This is a creator challenge, not a wager: viewers never receive an outcome-based prize.

### Audience and personas

| Persona | Need | MVP outcome |
|---|---|---|
| Viewer creator | Propose a clear challenge and fund it | Signed wallet transaction creates a verifiable escrow contribution |
| Viewer supporter | Choose a quest and add funding | One changeable vote per round; additional SQUSD does not add votes |
| Streamer | Decide whether to attempt a selected quest | Only their wallet can accept or reject; success receives payout |
| Verifier operator | Make bounded, evidence-based decisions | Structured observations, authorized on-chain result, review fallback |
| Administrator | Moderate templates and inspect failures | Role-limited review and audit access; no arbitrary fund withdrawal |

### Complete user journeys

1. **Viewer success:** connect wallet → sign authentication challenge → open a live room → choose `RACE_WIN` rules → create a draft → sign initial SQUSD deposit → wait for finalized on-chain funding → see quest enter the round → vote → see deterministic winner → watch streamer accept and attempt → inspect evidence result and real payout signature.
2. **Supporter:** authenticate → change one vote before round deadline → contribute SQUSD separately → see on-chain total after reconciliation → on a losing, failed, rejected, cancelled, or expired quest, sign an individual refund claim and inspect the signature.
3. **Streamer:** authenticate → create a stream session → configure supported game and external video link → receive selected quest and acceptance deadline → accept/reject with wallet signature → provide bounded gameplay evidence → see result and earnings.
4. **Verifier/admin:** process queued evidence → validate format/session/hash → extract observations → apply deterministic rules → submit success/failure with the authorized verifier key or route uncertainty to manual review → record decision and audit trail. A review timeout enables eventual refund.

## 2. Scope and requirements

**MVP P0:** wallet authentication; local validator and Anchor escrow; six-decimal valueless SQUSD; funded quest creation and multiple contributors; stream room; 60-second, wallet-based off-chain voting with deterministic winner selection; streamer acceptance/rejection and countdown; GTA V `RACE_WIN` evidence upload, OCR-assisted verification and manual review; authorized settlement, individual refunds, real-time room events, transaction history and reconciliation; local tests and a reproducible Devnet demonstration. `RACE_POSITION`, `RACE_TIME`, and `MISSION_COMPLETE` are specified but enabled only after verified fixtures and tests exist.

**Out of MVP:** real USDC/mainnet money, gambling, arbitrary auto-paid natural-language quests, NFTs, speculative token, GTA VI verification, payment channels, sponsored fees, advanced disputes, decentralized verifiers, commercial launch. P1 can add OBS overlay, dashboards, leaderboard, additional templates, and moderation UI. P2 can add other games, payment channels, sponsored transactions, and independent verifiers.

### Functional requirements

| ID | Requirement | Evidence of completion |
|---|---|---|
| F1 | Authenticate by signed, expiring, single-use wallet challenge | Replay and wrong-wallet tests |
| F2 | Fund quest on-chain before voting eligibility | Finalized vault balance and contribution account match UI |
| F3 | Vote once per wallet per round, with changes allowed | Unique database constraint and deadline tests |
| F4 | Resolve winner by votes, then reward, then earliest finalized funding slot (timestamp fallback), then quest ID | Concurrent-close and tie tests |
| F5 | Only selected quest may be accepted in integrated mode | Coordinator authorization plus streamer signer; expiry paths |
| F6 | Payout once or refund each contributor once | Local validator adversarial tests |
| F7 | Verify `RACE_WIN` using real observations, or review uncertainty | Fixture tests with success, failure, and ambiguity |
| F8 | Show server-authoritative timers, events and real transaction state | End-to-end scenarios and reconnect test |

### Non-functional requirements

Financial state comes from finalized on-chain data; PostgreSQL is authoritative for voting and stream metadata. Amounts use unsigned integer base units, checked arithmetic, UTC timestamps, bounded uploads, validation, rate limits, RBAC, structured logs, idempotency keys, and recoverable failures. The UI is responsive, keyboard accessible, readable at mobile widths, and never invents wallets, streams, ranks, transaction signatures, or OCR confidence. Latency is measured from wallet request through submission and finalization; no fixed finality promise is shown.

## 3. System architecture

```mermaid
flowchart LR
  V[Viewer] --> W[Next.js web]
  S[Streamer] --> W
  A[Admin] --> W
  W -->|REST / WebSocket| API[FastAPI]
  W -->|Wallet Standard signer| RPC[Solana RPC]
  API --> DB[(PostgreSQL)]
  API --> Store[(Evidence storage)]
  API --> Worker[Verification worker]
  Worker --> Store
  Worker -->|authorized signer| RPC
  RPC --> Program[Anchor streamquest program]
  Program --> Vault[(SPL escrow vaults)]
  RPC --> Reconciler[Chain reconciler]
  Reconciler --> DB
  OBS[Optional OBS browser source] --> W
```

**Frontend:** Next.js App Router, strict TypeScript, Tailwind CSS, accessible components, TanStack Query for server state, Zod/React Hook Form for forms, Wallet Standard via Solana Kit. Isolate transaction preparation/signing, status display, and server reads. Features: discovery, stream room, quest creation/detail, wallet history, streamer area, admin review, optional overlay.

**Backend:** FastAPI/Pydantic/SQLAlchemy/Alembic with PostgreSQL, wallet challenge/login sessions, role checks, stream/quest metadata and finalized funding reconciliation. Phase 4 adds wallet-based voting, locked deterministic round close, durable versioned room events, and policies for selecting the winner and streamer decisions. Phase 5 adds private bounded evidence intake, a PostgreSQL worker queue, deterministic GTA V `RACE_WIN` OCR, review fallback, and authorized verifier/expiry transaction reconciliation. The runtime RPC path checks the program instruction, signer, mint, amount, quest/contribution PDA, vault, token transfer, Quest account state and finalized actions. The API never signs for the user or treats a client-supplied signature as proof of payment.

**Blockchain:** The Phase 1 Anchor Rust program uses classic SPL Token and associated token accounts with a valueless six-decimal local mint. PDA per quest and contributor; quest PDA controls its escrow vault. Program checks signers, seeds, owner/mint/authority, states, deadlines, destinations, arithmetic, and one-time settlement. The trusted coordinator signs selection or refundable transitions directly on-chain; the streamer separately signs acceptance. The coordinator cannot redirect funds. Program details and trust limits are in [docs/BLOCKCHAIN.md](docs/BLOCKCHAIN.md).

**Authority boundaries:** Solana is authoritative for deposits, balance, payout, refund and quest financial state. PostgreSQL is authoritative for users, streams, rounds, votes, metadata, jobs and audit records. The verifier is a trusted service; evidence hashes prove post-upload integrity, not gameplay authenticity. Admins cannot withdraw escrow. Upgradability and verifier/coordinator keys remain explicit trust assumptions.

## 4. Quest, voting and escrow lifecycle

Create an immutable `rules_hash` from canonical template ID, parameters, streamer wallet, session ID and deadlines. A draft is off-chain until a quest PDA exists. A funded quest becomes voting-eligible only after the deposit is finalized and reconciled. One active quest per stream is enforced by the backend transaction and coordinator; the program does not verify vote totals. Votes are wallet-authenticated PostgreSQL rows, independent of contributions. The round closer locks the stream/round and selects by `(vote_count DESC, total_funded DESC, first_funding_slot ASC; legacy rows fall back to first_funded_at, quest_id ASC)`, then atomically records other funded quests as refundable intents. The final quest ID tie break removes ambiguity.

Funding stops at the contract's funding deadline; accepted funds freeze. The coordinator selects a funded quest after funding closes and before selection expiry, then the designated streamer signs acceptance. A rejection or acceptance timeout is refundable. Verification success enables one streamer payout (default 0 bps fee); verified failure and expired verification/review enable per-wallet claims. The contract never iterates over an unbounded contributor list. Refund claims remain available even if the platform is paused. Each funded path has a finite expiry or authorized refundable transition.

```mermaid
stateDiagram-v2
  [*] --> Created
  Created --> Funded: final deposit
  Created --> Refundable: cancelled / expired
  Funded --> Selected: off-chain round closes
  Funded --> Refundable: lost round / expired
  Selected --> Accepted: streamer + coordinator authorize
  Selected --> Refundable: rejected / timed out
  Accepted --> Verifying: evidence submitted
  Accepted --> Refundable: deadline expired
  Verifying --> VerifiedSuccess: trusted verifier succeeds
  Verifying --> Refundable: verified failure / timeout
  Verifying --> ManualReview: uncertain evidence
  ManualReview --> VerifiedSuccess: authorized resolution
  ManualReview --> Refundable: failure / review timeout
  VerifiedSuccess --> Paid: settle once
  Refundable --> Refunded: all claims complete
```

The Phase 1 program stores numeric `CREATED`, `FUNDED`, `SELECTED`, `ACCEPTED`, `VERIFIED_SUCCESS`, `REFUNDABLE`, `PAID`, and `REFUNDED` states. `Verifying` and `ManualReview` are off-chain coordination states. The diagram is a product lifecycle; it does not imply on-chain voting or evidence review. The backend must reconcile these states and enforce one selected quest per stream.

## 5. Data and interfaces

PostgreSQL entities: users, streamer_profiles, games, stream_sessions, voting_rounds, quests, votes, contributions, evidence, verification_jobs, transactions, disputes (future-gated), audit_logs, notifications (P1). UUID application keys; unique wallet, one vote `(round_id,user_id)`, unique transaction signature and contribution event identity; foreign keys and UTC timestamps. Detailed schema, indexes, ownership and ERD: [docs/DATABASE.md](docs/DATABASE.md).

Versioned REST `/api/v1` exposes auth, streams, quests, voting, evidence/verification, blockchain reconciliation, and admin review. Financial writes return unsigned transaction intent or reconcile a signed transaction; they do not claim success until chain confirmation. WebSocket `/ws/streams/{id}` publishes versioned, ordered state hints; reconnect fetches authoritative REST state. Contracts and event catalog: [docs/API.md](docs/API.md).

## 6. Verification and game adapters

Evidence is limited to supported short video and screenshots. Validate type, bytes, duration and content hash; store privately. FFmpeg extracts bounded frames, grayscale/contrast preprocessing prepares images, and Tesseract produces observations with an explicitly uncalibrated engine score. `GTA5Adapter` applies deterministic rules for `SUCCESS`, `FAILURE` or `MANUAL_REVIEW`. Ambiguous identity, unsupported layout, missing result context, OCR error or contradictory frames are review cases, never automatic settlement. The 55-point threshold is provisional and cannot be called calibrated until a representative set of authorized gameplay layouts or recordings is evaluated. Initial screenshot cases are documented in `docs/AI_VERIFICATION.md`; scanning currently covers only the first five result rows. `GTA6Adapter` is disabled. [docs/AI_VERIFICATION.md](docs/AI_VERIFICATION.md).

## 7. Livestream and experience design

StreamQuest runs alongside official livestream platforms and never changes game files or bypasses anti-cheat. Creator-published rooms accept Twitch channel or YouTube video links and store the normalized provider and identifier. Visitors can watch through the provider player or its external link. Open room status records publication in StreamQuest. Providers control video availability. GTA V rooms also support `RACE_WIN` quests. Local prerecorded demonstration footage is labeled. The optional P1 OBS Browser Source remains deferred.

Visual direction: dark gaming interface, restrained violet/cyan accent, high-contrast typography, card layout, clear status labels, visible Devnet/SQUSD test-token badge, accessible focus and reduced-motion support. No generated art. Prioritize stream room over landing page. Design tokens and route inventory: [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md).

## 8. Security, errors and trust

Threats include forged wallet authentication, replayed transactions, wrong mint/account substitution, double claims, malicious coordinators/verifiers, Sybil voting, evidence reuse/tampering, XSS, storage abuse and stuck funds. Controls are nonce expiry/consumption, signed intent, PDA and token constraints, bounded deadlines, claim flags, backend rate limits/RBAC, content validation, hash checks, audit logs, reconciliation and emergency pause that preserves refunds. Unexpected chain state blocks financial UI actions and triggers inspection. Failed/uncertain submission checks signature and accounts before retry. Errors identify the failed step without revealing secrets. See [docs/SECURITY.md](docs/SECURITY.md).

Public disclosures: off-chain voting; trusted verifier/coordinator; wallet voting is Sybil-prone; evidence can be manipulated; program protects payment rules, not truth of footage; unaudited contract; valueless test token; users may need Devnet SOL; upgrade authority risk.

## 9. Technology decisions and environment

Use pnpm for TypeScript, Python service/worker, Anchor workspace, local PostgreSQL and local Solana validator in WSL2 Ubuntu. Phase 1 installed Rust host 1.89.0, Anchor/AVM 1.2.2, Solana CLI/validator 4.1.2, platform-tools v1.57, Node 24.15.0 and pnpm 10.11.0. Phase 2 installed PostgreSQL 18.6 and Python 3.14 with the locked API dependencies, and verified migrations and tests. Windows tooling remains available; Docker daemon is unavailable. Full setup: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

**Dependency strategy:** The Phase 1 Anchor `1.2.2` / Solana `4.1.2` pair passed an SBF build and seven local-validator integration scenarios. `blockchain/Anchor.toml`, `rust-toolchain.toml`, Cargo and pnpm lockfiles pin the contract/test toolchain. Phase 2 pins FastAPI 0.115.12, SQLAlchemy 2.0.58, Alembic 1.15.2 and PostgreSQL 18 through `apps/api/requirements.lock`; the Linux tests use Python 3.14. The Anchor test harness uses `@anchor-lang/core` with legacy `@solana/web3.js` v1. Frontend pins patched Next.js and `eslint-config-next` 15.5.29 and React 19.0.0; typecheck, lint and production build passed on that version. For new frontend code prefer Solana Kit + Wallet Standard through a separate client adapter. Version rationale: [docs/DECISIONS.md](docs/DECISIONS.md).

Solana's official upgrade page reports Alpenglow active on Devnet as of 2026-09-25. Treat target latency as network-dependent: measure signing, submission, confirmation, finalization and end-to-end times. Current official finality guidance says `confirmed` and `finalized` converge under Alpenglow; prefer `finalized` for settlement and preserve separate observed timestamps/status fields if reported. Do not hardcode a 150 ms claim for Devnet. Payment channels and sponsored fees remain future options, not MVP dependencies.

## 10. Milestones and acceptance

| Phase | Deliverable | Exit gate |
|---|---|---|
| 0 Planning | This plan, supporting documents, task list, agent rules, handoff | All required files exist; scope and blockers recorded |
| 1 Blockchain | Anchor program, SQUSD tooling, local validator | Real multi-party deposit, payout and individual refund; adversarial tests pass |
| 2 Backend | FastAPI, PostgreSQL, migrations, auth, reconciliation | Wallet replay rejected; finalized chain data reconciled |
| 3 Frontend | Next.js room and wallet flows | Real backend/chain integration, responsive transaction states |
| 4 Community | Voting, atomic close, live room, acceptance | Tie and concurrency tests; only selected quest accepted |
| 5 Verification | Evidence intake, GTA V `RACE_WIN` OCR worker, review and verifier action | Real screenshot acceptance covers first/other place, wrong player, missing result context and low-resolution review; real-image PostgreSQL duplicate test and latest API suite pass; provisional OCR threshold reviewed against authorized screenshots and explicitly derived resolution variants; authorized verifier and timeout recovery reconciled through API/local validator |
| 6 Integration | Success/failure/refund flows | Six end-to-end scenarios with real local chain transactions |
| 7 Release | Lint/test/security, Devnet, demo | Reproducible demonstration with recorded signatures and limitations |

At each phase end: run relevant checks, update `PROJECT_MASTER_PLAN.md`, `TASKS.md`, `AGENTS.md`, `CHANGELOG.md`, and `HANDOFF.md`; stop for user approval. The overall MVP definition of done is the Phase 7 gate plus a responsive app, real wallet auth, real SQUSD escrow and signatures, community voting, verified `RACE_WIN`, payout/refunds, reconciliation and documented limitations. [docs/TESTING.md](docs/TESTING.md) contains the test matrix; [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) contains the three-minute demonstration.

## 11. Demonstration, limitations and roadmap

Demo with viewer A, viewer B and streamer test wallets: mint valueless SQUSD, fund a `RACE_WIN` quest, add a contribution, vote, accept, use labeled recorded evidence, submit authorized success, and inspect real payout signature and Explorer link. Repeat with a failing result and per-wallet refunds. Do not imply footage is live. Commercial options later include successful-quest fees, premium creator tools, sponsored challenges, analytics and adapter licensing; no real-value monetization in MVP. Before launch, review publisher and platform terms, finance and moderation obligations.

Phase 3 exit evidence: the source helper completed a real create/fund/reconcile flow against the disposable local validator, PostgreSQL API and test signer; API projection showed the quest funded for 1,250,000 base units. The API suite, contract suite, and frontend checks are documented in `HANDOFF.md`. API CORS is restricted to one configurable explicit web origin, and metadata retry is idempotent. Browser viewport checks at 1440, 1024, 900, 768, 600 and 390px found and fixed mobile player/wallet sizing and tablet sidebar overlap; final measurements showed no horizontal overflow. Mobile navigation and quest-dialog keyboard focus behavior passed. A real Wallet Standard extension click-through was not performed because no browser extension was connected; the source-helper E2E used a disposable localnet signer.

Phase 4 exit evidence: migrations through `0003_funding_slot` downgraded to `0001_foundation` and upgraded to head on the isolated PostgreSQL test database. The complete API suite passed 23 tests (148 deprecation warnings). Tests cover one changeable vote per wallet, deadline enforcement, the full deterministic tie break, concurrent close idempotency, stream-owner-only round start, streamer authorization for the closed-round winner, versioned WebSocket replay, and REST state recovery. Synthetic finalized-RPC fixtures verify coordinator and streamer instruction/signer/state checks. `pnpm typecheck`, `pnpm lint`, and `pnpm build` pass. The room now reads actual API voting state, submits votes, displays server timers/events and offers wallet-signed coordinator/streamer actions. The browser Wallet Standard signing path was not exercised because no extension was connected.

Phase 5 exit evidence: the current API suite passed 49 tests with zero skips and 511 warnings on isolated PostgreSQL 18 / Ubuntu Python 3.14.4. Migration upgrade/downgrade/re-upgrade, real screenshot upload-to-worker OCR and duplicate rejection passed. A review of 15 original/explicitly derived OCR observations at three thresholds produced 45 evaluations with zero incorrect automatic outcomes in this small sample. Retain 55 as a provisional local-development engine-score cutoff; it is not statistically calibrated. See `docs/PHASE5_ACCEPTANCE.md` and its raw JSON report. Earlier eight-scenario actual Anchor acceptance and actual finalized verifier/expiry API reconciliation remain recorded in `HANDOFF.md`. These tests cover the Phase 5 gate; Phase 6 must combine them into complete validator/API flows.

Trust limitations remain: the Anchor program has no stream/round identity or vote tally, so a malicious coordinator can bypass the API, select multiple quests, or mark the rightful winner refundable. The API constrains its official action path, and the trust boundary must remain disclosed. A loser is only refund-eligible on chain after its coordinator transaction is finalized; the database stores an intent until then. The verifier and upgrade authority remain trusted. Direct third-party token transfers into a vault can leave surplus that prevents account closure; address this before a publicly hosted production launch; the local/Devnet demo retains the disclosed limit. Phase 5 OCR is not calibrated; current screenshot cases are sparse and row scanning covers only the first five placements. Threshold review and current-code duplicate/API regression checks passed for local development; production calibration remains release hardening. Phase 6 settlement acceptance is complete. Future: P1 overlay and richer creator features; P2 GTA VI after real evidence, payment channels, sponsorship and independent verification.

Phase 6 exit evidence: six actual-validator/API scenarios passed with signed login, actual funding, unshortened 60-second voting, selection, streamer decisions, real evidence/OCR or explicit operator review, authorized verifier/expiry and finalized settlement reconciliation. Single/multiple success and manual review paid the streamer and a 250-bps configured fee; failure, rejection and expiry returned original individual contributions. Real vault balances are zero and REST/on-chain terminal states match. Raw signatures, public addresses and observed token deltas: `docs/PHASE6_RESULTS.json`; reproduction and limitations: `docs/PHASE6_INTEGRATION.md`. The optional OBS overlay was deferred. No Devnet/mainnet transaction was sent.

Phase 7 progress: funding snapshot concurrency and event-loop row-lock liveness were fixed and tested; nonce verification enforces the current domain/cluster. Runtime rejects mainnet and verifies Devnet genesis. Patched Python lock: zero known audit findings; Cargo lock: zero known vulnerabilities, one SDK maintenance warning; the fresh npm scan after wallet-context pinning retained zero critical/high/low and three reviewed moderate transitive stream-json advisories. Source, API, frontend and actual local-validator checks are recorded in `docs/PHASE7_SECURITY_REVIEW.md` and `HANDOFF.md`. The separately keyed Devnet executable and its exact deployed artifact hash are verified, and actual SQUSD/config/actors are bootstrapped. See `docs/DEVNET_FUNDING.md` and `docs/DEVNET_DEPLOYMENT.json`.

The actual Devnet demonstration completed both scenarios: 2 SQUSD paid to the streamer and two separate 1-SQUSD refunds, with matching terminal API/chain states, empty vaults and zero liabilities. An unseen payout was stopped, inspected, proved expired and recovered against the original funded/voted/verified quest. Independent finalized-RPC acceptance passed; see `docs/DEVNET_DEMO.md` and `docs/DEVNET_ACCEPTANCE.json`. Historical screenshot replay remains explicit. Preserve all completed journals and do not automatically rerun funded scenarios. Actual spoken timing and browser-extension signing remain unchecked.
