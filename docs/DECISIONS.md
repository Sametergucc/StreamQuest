# Architecture decision record

## Phase 4 — funding and selection windows

Voting starts only after a quest's on-chain funding deadline, so community votes cannot select a quest that can still receive new funds. The default wallet flow allows one hour to fund, a ten-minute coordinator selection window after funding closes, then a five-minute streamer acceptance window. A round itself remains exactly 60 seconds; the API includes only funded quests whose selection deadline leaves room for the entire round. This leaves time for the round and a finalized coordinator transaction while keeping the Anchor program's deadline checks authoritative. Losing-quest refund eligibility remains an off-chain intent until the coordinator's finalized `mark_refundable` transaction is reconciled.

## ADR-001 — Split financial and community authority (2026-11-26)

**Decision:** Solana Anchor controls custody and payouts; PostgreSQL controls voting, streams and metadata. **Why:** per-vote chain transactions would slow and complicate the MVP, while custody must be auditable. **Trade-off:** voting/coordinator are trusted and Sybil-prone. The coordinator signs `select_quest` on-chain; it cannot redirect funds, but the program cannot verify the off-chain vote winner or prevent multiple selections for one stream. Phase 4 backend must enforce that policy and disclose the trust limit.

## ADR-002 — Valueless classic SPL SQUSD (2026-11-26)

**Decision:** Six-decimal test mint, integer base units and zero default fee. **Why:** demonstrates real escrow without real-money risk or Token-2022 transfer extensions. **Trade-off:** no real financial utility; users still may need Devnet SOL for fees.

## ADR-003 — Approved `RACE_WIN` first (2026-11-26)

**Decision:** GTA V race first-place template and deterministic rules after OCR. **Why:** an observable result supports a testable end-to-end flow. **Trade-off:** imperfect footage and fraud require trusted review; no arbitrary natural-language auto-payout.

## ADR-004 — Candidate toolchain, validate before pinning (2026-11-26)

**Decision:** Pin Anchor CLI/crates `1.2.2`, Solana CLI `4.1.2`, platform-tools `v1.57`, SBPF v3, Rust host `1.89.0`, pnpm `10.11.0`, and exact TS test dependencies with lockfiles. **Why:** [Anchor 1.2.2 release notes](https://www.anchor-lang.com/docs/updates/release-notes/1-2-2) recommend the Solana pair, and it was built locally in Phase 1. The test harness uses `@anchor-lang/core` and legacy `@solana/web3.js` v1 because the [Anchor TypeScript client](https://www.anchor-lang.com/docs/clients/typescript) requires it. The future frontend may use Solana Kit/Wallet Standard via a separate client layer; do not mix those transaction libraries in one code path without an explicit adapter. Frontend/Python versions are pinned in their phases.

## ADR-005 — Explicit finality and latency (2026-11-26)

**Decision:** Settle against `finalized`, record submitted/confirmed/finalized observations and real elapsed times. **Why:** [Solana upgrades](https://solana.com/upgrades) reports Alpenglow active on Devnet, and [official finality guidance](https://solana.com/developers/docs/defi/finality) says confirmed/finalized converge under it. **Trade-off:** RPC/provider timing differs; the interface makes no guaranteed millisecond claim, and code must tolerate future commitment changes.

## ADR-006 — Phase boundaries and file structure (2026-11-26)

**Decision:** This session creates documentation/configuration only; source directories and scripts arrive in implementing phases. **Why:** the user requested one phase at a time and an approval stop after each phase. **Trade-off:** Phase 0 cannot run application tests and its architecture is provisional where noted.

## ADR-007 — Phase 1 escrow authority and recovery (2026-11-26)

**Decision:** The coordinator signs `select_quest` directly after funding closes and before a selection deadline; a detached signature is not used. The creator may cancel before funding closes, the coordinator may mark nonwinners refundable, and anyone may expire an unselected quest after selection deadline, a selected quest after acceptance deadline, or an accepted quest after verification deadline. A failed verification immediately makes funds refundable. `outstanding_liability` and `open_contributions` gate account closure. **Why:** every funded path has a finite recovery action, including verifier/coordinator outages. **Trade-off:** a malicious coordinator can select several quests or refund the true winner; stream/round enforcement is a Phase 4 backend duty. The program trusts the verifier's evidence timing.

## ADR-008 — Upgrade authority initializes config (2026-11-26)

**Decision:** `initialize_config` checks the executable program and its ProgramData account and requires the upgrade authority signer. **Why:** prevents another wallet from front-running first initialization. **Trade-off:** the upgrade authority remains trusted and needs secure storage; immutable deployments require config initialized before authority revocation.

## Open decisions for later phases

- Backend enforcement that exactly one coordinator-selected quest is active per stream and its vote result matches the selected PDA.
- Key rotation/multisig and independent review before Devnet or any real-value deployment.
- Real GTA V fixture outcomes and a defensible OCR confidence threshold.
- Production private object storage, encryption, retention/deletion, malware scanning and request rate limits.

## ADR-009 — Phase 2 auth and finalized funding projection (2026-11-26)

**Decision:** PostgreSQL stores single-use wallet challenges, hashed opaque sessions, draft stream/quest metadata, funding intents and an idempotent contribution projection. The runtime reconciler reads Solana `getTransaction` and `getAccountInfo` at `finalized`, validates Anchor instruction data, signer, PDAs, mint, checked SPL transfer and Quest account fields, and only then commits a contribution. **Why:** a client-supplied signature is insufficient proof of a deposit. **Trade-off:** funding is the only transaction type reconciled in Phase 2; broader settlement scenarios remain Phase 6 integration work. The initial migration uses UUID-formatted string IDs for portability; native PostgreSQL UUID columns can be migrated later. Streamer/admin roles are trusted operator assignments until an administrative workflow exists.

## ADR-010 — Bounded OCR with human review (2026-11-27)

**Decision:** Phase 5 accepts bounded PNG/JPEG/WebP/MP4/WebM evidence into private local storage, hashes it, and processes it through a PostgreSQL queue. The first adapter is deterministic GTA V `RACE_WIN`; OCR ambiguity, unsupported context and processing errors route to manual review. Only the configured on-chain verifier may submit the result, while a permissionless on-chain expiry preserves refund recovery. **Why:** evidence processing must not silently determine escrow state and must remain bounded under untrusted uploads. **Trade-off:** Tesseract scores are uncalibrated; the provisional 55 threshold and result-layout logic require real licensed/user-provided gameplay fixtures. Local storage is unencrypted and not a production storage adapter. Generated smoke images/video are tool fixtures only.

## ADR-011 — Read native GTA V race-result tables (2026-11-27)

**Decision:** In addition to the text-marker fallback, detect the GTA Online pink `POSITION` table header and OCR enlarged player-name cells from the first five rows. Derive position from row order under the recognized header. For this path, compare the header and player-name crop scores and retain the full-frame score separately. Disable CSV quote handling while parsing Tesseract TSV so OCR punctuation cannot merge records. **Why:** the first real result screenshots use a leaderboard layout without a `RACE RESULTS` title, and full-frame OCR failed to identify the player row. **Trade-off:** the detector is layout-specific, only scans the top five places, and has been evaluated on a small screenshot set rather than creator-stream recordings. Keep the 55 threshold provisional; ambiguous or unsupported layouts remain in manual review until additional licensed footage and disposable-PostgreSQL duplicate acceptance pass.

## ADR-012 — Accept reviewed provisional OCR for local development (2026-11-27)

**Decision:** Close Phase 5's local-development gate after the current 49-test API suite, actual screenshot upload/worker/PostgreSQL duplicate checks, earlier actual-validator reconciliation and the documented threshold review pass. Retain 55 as a provisional score cutoff. **Evidence:** four source screenshots, five identity/context cases and explicitly derived resolution variants yielded 15 OCR observations and 45 evaluations at 55/65/75, with no incorrect automatic outcomes in this sample; raising the threshold lost correctly recognized second-place cases. **Scope clarification:** the original exit criterion requires threshold review, not a statistically calibrated production verifier. The preceding in-progress handoff requested broader review; the completed resolution sensitivity review is broader test coverage, but not additional independent gameplay or a substitute for a representative recording corpus. No optimal threshold, false-accept rate, creator-stream authenticity or production robustness is established. These limitations remain release hardening. Mandatory authorized verifier signatures, manual review and permissionless timeout recovery remain in force. Phase 6 must test complete chain/API settlement flows; stop at this boundary for the user's next approval. See `docs/PHASE5_ACCEPTANCE.md` and the raw threshold report.

## ADR-013 — Reconcile settlement from exact finalized transfers (2026-11-27)

**Decision:** Add payout/refund prepare and reconcile endpoints using the existing `ChainAction` receipt table, Quest row locks, audits and durable room events; no schema migration is required. Read financial amounts, outstanding liability, snapshotted fee basis points and refunded flags from finalized program accounts. Validate exact ordered Anchor accounts and the complete multiset of relevant checked SPL transfers. Payout is permissionless with fixed canonical streamer/fee token accounts; refunds require the original contributor signer. Prepare token-account metadata so the browser can create canonical accounts idempotently before signing. **Why:** Phase 6 requires a real API projection of settlement, not only a successful contract test or a client-provided success flag. **Trade-off:** canonical ATAs are the supported API path although the contract allows other correctly owned token accounts. Reconcile before closing on-chain Quest/Contribution accounts; closed-account historical recovery is not implemented. Known signatures are checked again, never automatically resubmitted. The isolated six-scenario harness uses real chain RPC and signed APIs, with explicit role provisioning and a deliberately labeled manual-review decision; no gameplay authenticity claim follows from that test. The optional OBS overlay is deferred to keep settlement acceptance first.

## ADR-014 — Prepare a guarded Devnet demonstration while funding is unavailable (2026-11-27)

**Decision:** Prepare a Devnet-only driver for two-contributor success and failure/refunds using signed authentication, a dedicated persistent loopback database, real 60-second voting and real OCR. Reuse reviewed bootstrap keys; journal each known signature before broadcast and refuse a replacement funded run if a journal already exists. Publish receipts and observed timings only after finalized balances, empty vaults and API/chain states match. **Why:** faucet funding is external, but the execution path can be made reviewable before funding arrives without inventing results or repeatedly requesting phase approval. **Trade-off:** source/type checks cannot prove Devnet acceptance. The historical screenshots and demo replay-window timestamps are labeled in the journal and stream/quest titles; they do not prove original gameplay capture time, live continuity, authenticity or anti-cheat. Browser-extension signing and the timed pitch remain separate. Faucet quotas are respected; provider-specific reset times are not guessed.

## ADR-015 — Defer Devnet and prepare the local-results presentation (2026-11-27)

**Decision:** Follow the user's instruction to record Devnet funding/deployment/bootstrap/public demo as not performed and scheduled for later, then continue independent Phase 7 presentation preparation. Keep the Devnet acceptance gates unchecked and preserve keys, tooling and reports. Use the existing actual local-validator regression as historical presentation evidence with explicit network labels and its observed 250-bps fee. **Why:** a faucet quota should not prevent preparing the spoken script, judge answers and rehearsal procedure. **Trade-off:** a script is not a timed performance, and local evidence does not satisfy public Devnet acceptance. Do not repeatedly return to faucet requests unless the user resumes that work or reports funding. The project and Phase 7 remain incomplete.

## ADR-016 — Preserve local runtime and recover the existing Devnet buffer (2026-11-27)

**Decision:** After the user requested local startup, provide persistent isolated local services and an honestly labeled draft stream authenticated by its actual signer. Pin and alias the wallet context across peer-specific package copies. After the user's later funding report, resume the same Phase 7 deployment: inspect the original partial buffer, write only byte differences with paced requests, persist signatures before submission, reject uncertain replacements, and verify the full finalized buffer hash before final deployment. Keep private CLI recovery diagnostics in ignored files. **Why:** temporary terminal-owned services stopped during interruption, and the CLI's parallel public-RPC upload hit rate limits. **Trade-off:** the local empty-wallet modal check is not extension-signing acceptance; buffer completion is not executable deployment or demo proof. No endpoint rotation or quota evasion is used. Respect [Solana's public RPC limits and Retry-After guidance](https://solana.com/developers/docs/references/clusters); loader writes follow the [official loader-v3 interface](https://github.com/anza-xyz/solana-sdk/blob/master/loader-v3-interface/src/instruction.rs) and are simulated before upload.

## ADR-017 — Separate deployment receipts from current account activity (2026-11-27)

**Decision:** Read the actual successful CLI deployment receipt for its signature, independently hash finalized ProgramData against the preserved artifact, and validate the reported SQUSD mint through its initialized six-decimal SPL account. Record consumed-buffer state separately from its historical upload proof. **Why:** a later config or quest transaction can become the newest signature for the program, and a consumed deployment buffer correctly becomes absent; neither should overwrite or invalidate the actual deployment receipt. **Trade-off:** readiness is a current account query, not a historical receipt replacement or proof that demo settlement passed. The paced-upload journal retained two expired-unseen writes and their later inspected replacements; only finalized known signatures and exact byte comparison allowed final deployment. No blind retry of an uncertain transfer was introduced.

## ADR-018 — Recover an inspected expired payout without replacing the funded quest (2026-11-27)

**Decision:** Stop on an uncertain payout, preserve its signature and inspect actual status, transaction history, Quest state and token balances. The first receipt lacked blockhash expiry metadata, so observe a fresh hash after its sender stopped and wait until that newer hash is invalid and finalized height exceeds its last-valid height; check the old signature remains absent. A targeted recovery then rechecks this proof and the actual unpaid escrow before signing a replacement payout, retaining existing funding, voting, evidence and verification. Back up the original journal, write future receipt blockhash/last-valid height before sending, and update journals atomically with fsync. **Why:** restarting the entire demo would create new financial activity and leave the original funded quest unresolved; a polling timeout alone does not establish failure. **Trade-off:** expiry/account inspection is required before any replacement, and a visible original transaction must be reconciled by its actual signature instead. This targeted mode is not a general automatic retry mechanism. A completed public report still requires both real terminal scenarios and exact observed balances.

## ADR-019 — Adapt the supplied Orbit reference to the stream room (2026-11-27)

The requested redesign adapts the reference's circular illustration, changing accent arc, two-weight title, detail card, and card selector to Stream, Challenge, Vote, and Result. A reusable React component in `apps/web/src/components/ui` uses CSS for motion and the existing Lucide icons for artwork. Vertical scrolling remains available so the full room and its actions stay reachable.

The guide actions link to real room panels and the existing quest dialog. The queue shows current round entries alongside other API quests so earlier refund actions remain reachable during later rounds. The vote control appears only on current round entries. Section links replace sample channel cards and placeholder navigation. The quest progress row uses known API statuses and omits progression for ambiguous recovery states. This work belongs to the current Phase 7 frontend and leaves its manual signing and timed presentation checks open.

## ADR-020 — Separate StreamQuest's welcome, entry, and room (2026-11-28)

The user requested an introductory first page and a distinct entry URL whose final screen will be designed later. The welcome page at `/` uses the supplied day and night footage as atmosphere and describes the actual quest flow. `/enter` provides a temporary continuation to `/room`. The room layout owns the wallet provider, so the public welcome page can load without a wallet or a configured stream. Both scene controls stay optional. The media implementation uses muted playback, on-demand night loading, and a reduced-motion fallback.

## ADR-021 — Browse games before entering a creator's broadcast room (2026-11-28)

The game gallery replaces the temporary entry in ADR-020. The design adapts the Phantom reference's depth, image captions, looping drag, and spotlight to six game categories with direct links. Creators publish a Twitch channel or YouTube video into a selected game. The backend accepts approved HTTPS provider paths and stores the normalized identifier. The embed and provider link are built from that identifier. Closing a room removes it from discovery and retains its metadata and quest history. Migration `0005_game_streams` backfills existing rooms to `gta5` and enforces one open video room per creator per game. Provider availability, sender account ownership, and stream capture are outside the publication flow. Race quest creation is limited to GTA V.

## ADR-022 — Activate local creator access with the first published room (2026-11-28)

Fresh signed-in wallets start as viewers. The dedicated local preview opts into streamer self-registration through a validated first broadcast request. The API locks the current account role and commits the viewer-to-streamer transition with room creation. Operator assignment from ADR-009 applies on Devnet and in configurations that leave local self-registration off. Streamer activation grants publication of rooms owned by that wallet. Existing admin, coordinator, verifier, settlement and ownership checks apply independently.

## ADR-023 — Keep the community challenge panel in the player (2026-11-28)

The GTA V broadcast view places the video before the guide and the reward field below the player. The amount is passed as a decimal string to the existing signed challenge form. The translucent expandable panel reads the same room and round data as the quest queue, and submits votes through the same authenticated action. StreamQuest requests fullscreen for a parent containing both video and panel. The viewport-sized fallback keeps both available in embedded browsers. A viewer can leave fullscreen to connect a wallet. Existing game eligibility, finalized funding and voting rules apply.

## ADR-024 — Apply Kinetic Grid to game selection (2026-11-28)

The supplied Kinetic Grid is a decorative canvas in the gallery's own stacking context. It measures the gallery container and schedules animation frames while the pointer highlight or a click ripple is changing. The CSS fallback is a static grid. The canvas receives no pointer events, so gallery dragging, keyboard controls, and links keep their normal targets.

## ADR-025 — Show community challenges on every broadcast (2026-11-28)

GTA VI and other game rooms now drive the same player overlay with their own community proposal and vote endpoints. An authenticated wallet may propose a challenge with an optional suggested amount and change its single room vote. A room-scoped lock coordinates proposals, votes, and closure. The room owner can confirm the highest-voted proposal, with ties resolved by creation time and ID. Suggested amounts are metadata. The GTA V race adapter and funded quest lifecycle retain their existing behavior.

## ADR-026 — Separate streamer decisions and viewer actions (2026-11-28)

The watch UI uses the connected wallet and the room's streamer address to present owner controls. The server checks the authenticated identity on every action. Viewers of a published room propose and vote. The owner manages the ballot and can record one accepted or declined decision on its selected community proposal. In a GTA V broadcast, the streamer panel uses the existing signed and finalized race actions. Both roles use the white translucent player surfaces.

## ADR-027 — Restore player fullscreen and adopt supplied branding (2026-11-28)

The player had disabled iframe fullscreen and hidden YouTube's fullscreen control when a challenge overlay was present. Enable fullscreen on both embeds and provide a separate StreamQuest control inside the video. The StreamQuest control expands the shared video and challenge stage and falls back to a viewport-sized layout where the Fullscreen API is unavailable. The provider control expands its own player.

Use the user-supplied PNG as the shared brand asset. The brand link uses a luminance mask and alternate crop to show the wordmark or compact symbol on translucent surfaces. The welcome page uses white Liquid Glass over the existing muted footage.

## ADR-028 — Keep challenge creation and wallet selection in the fullscreen stage (2026-11-28)

The user wants challenge tools to stay visible throughout fullscreen viewing. The StreamQuest button expands the stage and is the fullscreen entry point inside a room. Browser permissions prevent the cross-origin player from expanding independently. The wallet selector mounts inside the stage in native fullscreen. The same challenge panel keeps its position, size and form state across inline, native and viewport-sized viewing. [Iframe permissions](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/allow) · [YouTube player parameters](https://developers.google.com/youtube/player_parameters)

The viewer composes the challenge directly in that panel. Community rules and suggested amounts are metadata. A funded GTA V quest uses SQUSD, and the optional race conditions are included in the existing rules-hash commitment. OCR cannot judge these additional conditions. The worker routes them to authorized manual review, where the reviewer can see the rules. Settlement still requires the finalized authorized verifier action.

## ADR-029 — Introduce all games and centralize navigation in the gallery (2026-11-28)

The public landing explains the shared challenge and voting experience across games. Scroll-linked CSS moves the video backdrop and reveals content on entry, with a static layout for reduced-motion preferences and browsers without scroll timelines. The game directory opens each published broadcast. The old standalone quest-room URL redirects to the gallery, and the race workflow stays in GTA V broadcasts. [CSS scroll-driven animations](https://www.w3.org/TR/scroll-animations-1/)

The landing identifies Solana as the reward network. The funding form retains SQUSD as the reward unit because the deployed program and reconciler use the configured six-decimal SPL mint. SOL covers network fees. The metadata for unfunded community proposals still denotes SQUSD estimates. A move to SOL rewards requires changes to on-chain custody, amount conversion, reconciliation, settlement and refunds. [Solana assets](https://solana.com/docs/tokens) · [Solana fees](https://solana.com/docs/core/fees)

## ADR-030 — Support test SOL rewards in an isolated deployment (2026-11-28)

The user chose SOL as the test reward for the separate Devnet deployment. A freshly initialized instance can use the canonical SPL wrapped SOL mint. The wallet contributes SOL by wrapping it and funding the existing quest vault in the same transaction. Verification, payout, fees and refunds retain exact SPL transfer checks. Payouts and refunds arrive as wrapped SOL in the recipient's token account. Its owner can redeem the wrapped balance as SOL by closing that account. New SOL amounts use nine decimal places and legacy SQUSD amounts use six. Community proposals store the unit for each suggested amount. [Sync native SOL](https://solana.com/docs/tokens/basics/sync-native) · [Close a token account](https://solana.com/docs/tokens/basics/close-account)

The existing Devnet program's immutable mint remains SQUSD. SOL startup checks the finalized program configuration and rejects a database with incompatible or legacy quests. New registrations record their configured mint. Use an independently authorized program and a separate migrated database for a new Devnet release. Preserve the existing program, keys, journals, and public receipts.

The approved SOL release uses a separate loader-v3 program, native mint configuration, PostgreSQL instance, frontend port and Devnet session cookie. The upload and setup journal records the signed transaction and its expiry before submission, and ProgramData is checked against the isolated artifact. The old SQUSD release retains its historical program and receipts. [SOL deployment](DEVNET_SOL.md)

## ADR-031 — Show Twitch channels in each game directory (2026-11-28)

Each game page displays three channels checked in its public Twitch Live Channels tab. On selection, the official player loads one channel using the current hostname as its parent. Channel picks are fixed, so they can go offline or change categories. The category link opens current listings. Twitch lists Counter-Strike 2 broadcasts under its Counter-Strike category. Quest and wallet actions belong to creator-published StreamQuest rooms. [Twitch video embeds](https://dev.twitch.tv/docs/embed/video-and-clips/) · [Twitch Get Streams authentication](https://dev.twitch.tv/docs/api/reference/streams#get-streams)

## ADR-032 — Add a sky transition to the welcome page (2026-11-28)

The quest explanation renders a full-width dusk sky using CSS gradients. The decorative cloud layer follows a view timeline, and the heading and cards animate when they enter the viewport. The existing section anchors remain usable. The base styles provide a static sky and fully visible content when the browser omits scroll timeline support or the user prefers reduced motion. [CSS scroll-driven animations](https://www.w3.org/TR/scroll-animations-1/)

## ADR-033 — Draw the quest timeline as the reader scrolls (2026-11-28)

The supplied example informed the progress line, markers, and alternating desktop cards. The page uses StreamQuest’s three quest steps and retains its dusk sky. The line and the active cards follow the measured marker positions, so wrapped text and the mobile stack keep their reading order. The base list remains visible before hydration and in reduced-motion mode. The cloud animation continues to use CSS view timelines.

## ADR-034 — Deploy public discovery independently of the local API (2026-11-28)

The Vercel build can enable `NEXT_PUBLIC_DISCOVERY_ONLY` to serve the home page, game gallery and Twitch channels. This mode shows an availability notice on the game directory and redirects room URLs to their game directory. Room publication and financial actions require a separate reachable HTTPS API, matching wallet authentication origin, a persistent database, and a verification worker. Stage only the Next.js application and its public assets for upload. [Vercel CLI deployments](https://vercel.com/docs/projects/deploy-from-cli)

Vercel can classify the first upload of a new project as Production. The successful Preview package uses a build guard that requires the Vercel-provided `VERCEL_ENV` to be `preview`. Include `.npmrc` so the remote frozen installation uses the lockfile's peer dependency setting. [Vercel system environment variables](https://vercel.com/docs/environment-variables/system-environment-variables)

The user requested direct public access. The dedicated discovery project had exactly one Ready deployment when its Vercel login setting was disabled. Anonymous HTTP checks verified the direct URL and all game pages. Keep this public project scoped to discovery builds. [Vercel Authentication project setting](https://vercel.com/docs/deployment-protection/methods-to-protect-deployments/vercel-authentication#how-to-manage-vercel-authentication-with-the-api)

## ADR-035 — Provide link-shared rooms in frontend preview

The public preview room form submits to the server without client-side JavaScript. The handler normalizes a supported Twitch or YouTube address into a provider and video ID, validates the game and title, and returns a 303 redirect. The watch route validates the game, title, and provider ID again and uses the existing embed player. Only the room title and normalized provider ID appear in the shared URL. Authenticated room publication, votes, and funding use the API-backed stack.
