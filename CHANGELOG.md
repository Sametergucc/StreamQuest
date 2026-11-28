# Changelog

## 2026-11-28 — Public watch-room form submission

- Moved the watch-room form above channel picks and made it work without client-side JavaScript. The form accepts common Twitch and YouTube links without an HTTPS prefix and reports invalid input beside the relevant field.
- Reassigned the stable Vercel address and verified anonymous submissions to Twitch and YouTube watch rooms.

## 2026-11-28 — Shareable watch rooms

- Added a watch-room form to all six Vercel game pages. Valid Twitch and YouTube links open the existing player with a room URL visitors can share.
- Assigned the stable `streamquest-watch-demo.vercel.app` address to the watch-room preview.

## 2026-11-28 — Vercel discovery preview

- Added an opt-in discovery build for the welcome page, game gallery and public Twitch channels. It renders an availability notice for StreamQuest rooms.
- Deployed the discovery build to Vercel Preview and made its direct URL public at the user's request. Verified eight pages without Vercel login.

## 2026-11-28 — Welcome quest timeline

- Added a scroll-drawn line and highlighted markers for the three home-page quest cards. The cards alternate on desktop and share a left rail on mobile.

## 2026-11-28 — Welcome section sky

- Added a full-width dusk sky, scroll-linked clouds and staggered glass cards to the “How a quest works” section. Kept a static reduced-motion layout.

## 2026-11-28 — Twitch channels by game

- Added three Twitch channels to each of the six game directories with an on-demand player and a link to Twitch's live category listings.

## 2026-11-28 — Separate SOL Devnet program

- Deployed a separate Devnet program, initialized its native wrapped SOL config, and recorded finalized deployment and setup receipts.
- Verified a 0.002 SOL payout, its redemption to native SOL and two separate 0.001 SOL refunds against finalized Devnet RPC. Published the demo and acceptance receipts.
- Started a local Devnet preview with a dedicated PostgreSQL instance, test signers, WebSocket events and a distinct session cookie.

## 2026-11-28 — SOL reward option

- Added support for initializing an isolated escrow instance with the native wrapped SOL mint and wrapping test SOL atomically when funding.
- Added mint-aware amount handling, finalized transfer checks, and recorded reward units for new quests and community suggestions.

## 2026-11-28 — Welcome and broadcast navigation

- Updated the welcome copy for all games and added scroll-linked backdrop and card motion.
- Removed the standalone Quest Room from navigation. The previous address redirects to the game gallery, and published GTA V broadcasts still host funded race quests.
- Replaced visible fullscreen labels with icons and clarified that SQUSD funds test rewards while SOL pays network fees.

## 2026-11-28 — Welcome video color

- Restored more color and contrast in the welcome footage and lightened the shading around the sides. Kept a darker area behind the headline.

## 2026-11-28 — On-video challenge tools

- Made fullscreen a room-level action for embedded video, challenge tools and wallet selection.
- Placed the fullscreen entry and exit control at the lower right of the player.
- Added a movable, resizable challenge panel and moved creation, voting and creator controls into it.
- Stored optional proposal rules. Additional GTA V race conditions are committed to the quest rules hash and route verification to manual review.

## 2026-11-28 — Player fullscreen and welcome branding

- Restored Twitch and YouTube fullscreen permissions and moved the StreamQuest fullscreen control onto the video so viewers can expand it with the challenge panel.
- Applied white Liquid Glass to the welcome navigation, actions and cards. Integrated the supplied StreamQuest wordmark and compact symbol across navigation.

## 2026-11-28 — White glass and streamer decisions

- Applied a white translucent treatment to watch controls, wallet actions, and the fullscreen challenge panel.
- Added a separate streamer panel for room owners and kept challenge proposals and votes in the viewer controls.
- Added owner-signed acceptance and decline for community picks. GTA V uses its existing on-chain decision workflow.

## 2026-11-28 — Challenge controls on every broadcast

- Connected GTA VI and other broadcasts to the player’s transparent challenge controls and fullscreen panel.
- Added wallet-authenticated community proposals, changeable votes, and host confirmation of the highest-voted choice. Suggested amounts are explicitly labeled.

## 2026-11-28 — Kinetic gallery background

- Added the supplied Kinetic Grid treatment to game selection, with pointer-driven blue highlights, click ripples, and a static reduced-motion grid.

## 2026-11-28 — Challenges beside the broadcast

- Moved the GTA V broadcast above the room guide. Added an SQUSD reward field and wallet-aware challenge action below the player.
- Added an expandable translucent challenge panel with room-backed voting and a fullscreen mode that keeps the panel attached to the video.

## 2026-11-28 — Local streamer onboarding

- A signed-in viewer in the local preview can activate streamer access by opening a first valid Twitch or YouTube room.
- Operator-assigned environments return an actionable access message. The default API and Devnet settings keep self-registration disabled.

## 2026-11-28 — Game discovery and broadcast rooms

- Replaced the temporary entry page with a draggable, looping game-art gallery led by GTA VI. The text index and previous/next buttons offer direct navigation.
- Added game directories, creator-authorized room publication, Twitch and YouTube players with external links, and owner-only closing. The migration backfills existing rooms to GTA V and keeps draft rooms out of the broadcast directory.
- Kept the GTA V quest room and scoped new race quests to GTA V, with quest creation using the selected room ID.

## 2026-11-28 — Welcome page and entry route

- Added a cinematic StreamQuest welcome page with the supplied day and night footage, a playback control, and a short description of the viewer and streamer flow.
- Routed the main entry action to `/enter` and moved the operational room to `/room`. The entry page links to the room while awaiting its separate product brief. The wallet provider is scoped to the room.
- Passed TypeScript, lint, and production build. Verified video controls, the complete entry navigation path, and an above-the-fold primary action at five viewport sizes.

## 2026-11-27 — Stream room Orbit redesign

- Adapted the supplied Orbit design into four interactive room cards. Redesigned the stream, quest queue, round result, activity, search, mobile navigation, and initial funding dialog around the existing room and wallet controls.
- Kept previously funded quests visible alongside the current round so relevant settlement controls remain available. Limited the vote action to current round quests and used actual API status for quest progress.
- Passed TypeScript, ESLint, and production build. Checked the live local draft at seven widths and exercised carousel, navigation, search, quest dialog, and wallet selector controls in the browser. Extension signing and timed presentation remain open.

## 2026-11-27 — Actual Devnet success/refunds and independent acceptance passed

- Completed the original success quest with an actual 2-SQUSD payout and the failure quest with two separate 1-SQUSD refunds. Both API/chain terminal states match; both vaults and outstanding liabilities are zero. Independent finalized-RPC signatures, transaction token deltas and Quest-account checks passed.
- The first payout stopped on uncertain finality. Read-only history/expiry/account inspection proved the old unseen attempt expired; targeted recovery preserved the original funded/voted/verified quest. New receipts persist blockhash/expiry height and journals use atomic/fsynced updates. No blind uncertain-transfer retry was used.
- Public evidence is in `DEVNET_DEMO_RESULTS.json`, `DEVNET_ACCEPTANCE.json` and `docs/DEVNET_DEMO.md`. Final local runtime recheck returned frontend HTTP 200/API ready with matching localnet genesis/mint/draft stream. The local application remains running; temporary Devnet demo services stopped with persistent data preserved.
- Timed spoken rehearsal and actual browser-extension signing remain unchecked. Phase 7 is still in progress; no next phase was started.
- Updated the presentation to actual public receipts (eight passages/332 words). Final checks passed: 55 local document links, consistent acceptance flags, five Python helpers' Ruff/format checks, shell syntax and 142-file secret heuristic with zero high-confidence findings. Prior full release suites were preserved rather than re-described as newly run.

## 2026-11-27 — Actual Devnet deployment and SQUSD bootstrap passed

- Recovered the original partial buffer with paced writes and known-signature inspection. Two expired unseen writes were identified; only their still-missing bytes were then submitted with fresh signatures. The finalized full buffer hash matched the prepared artifact.
- Final deployment succeeded; executable ProgramData independently matched SHA-256 `ece35255c2b384cec0d19c58f41dac82de98d2b521b423c7a7331b783c3c48dc`. The actual deployment signature and six-decimal SQUSD mint/config/actors are recorded in public JSON files.
- Bootstrap completed with bounded SDK 429 retries. The real Devnet payout/refund demo was launched; its success is not yet claimed. Timed pitch and extension signing remain pending; Phase 7 is open.

## 2026-11-27 — Local runtime launched; funded Devnet recovery underway

- Added hidden background local startup with a dedicated persistent PostgreSQL database/validator, real local SQUSD/config bootstrap, signed login and an explicitly labeled draft stream. The background restart retained the same genesis, mint and stream. Frontend HTTP 200/API ready and browser room data were checked.
- Pinned/aliased the wallet adapter to share one React context. Typecheck/lint passed; a clean browser page and wallet modal recorded no captured errors/warnings. No extension signature was approved.
- Verified 20 Devnet SOL funding. Initial CLI deployment left an inspected partial buffer under public RPC rate limits; added read-only account/hash inspection and paced, signature-journaled missing-chunk recovery. Executable program, Devnet mint and public demo remain pending. No replacement keys or buffers were discarded.

## 2026-11-27 — Devnet deferred; presentation package prepared

- Recorded the user's direction: Devnet funding, deployment, SQUSD bootstrap and public demo were not performed and will be completed later. Preserve unchecked release gates; independent Phase 7 work continues without repeated faucet requests.
- Prepared `docs/PITCH.md` with spoken presentation passages, recorded-local-result screen cues, exact success/refund amounts, judge questions and a rehearsal procedure. Kept observed local fees separate from planned zero-fee Devnet amounts.
- Actual spoken timing, video recording, browser-extension signing and public Devnet receipts remain unperformed. Phase 7 remains in progress.
- Documentation validation passed: eight spoken passages/333 words, 29 local link targets, observed payout/refund values matched to the raw report, and deferred/timed-performance flags kept false. Application code and prior test results were unchanged; no runtime suite was rerun.

## 2026-11-27 — Phase 7 demo continuation preparation (in progress)

- Added the Devnet-only success/refund demo driver, dedicated persistent local PostgreSQL/API/worker launcher and restricted authenticated-streamer role helper. It journals known signatures before broadcast and blocks replacement runs while a journal exists.
- Labeled historical screenshot replay and replay-window timestamps; added fields for actually observed finality/scenario timings. No real Devnet run, payout, refund, browser-wallet flow or pitch is claimed.
- Prettier/TypeScript, shell syntax, helper Ruff/Python compilation passed. The demo's missing-bootstrap guard exited 1 before starting services or sending a transaction; this is a guard check, not a successful demo.
- Rechecked actual Devnet readiness: zero lamports, no deployed program or reward mint. The user reports a GitHub faucet daily/rate limit; documented quota handling and independent faucet options without claiming a reset time or guaranteed funding. Phase 7 remains open.

## 2026-11-27 — Phase 7 release checks and Devnet preparation (in progress)

- Fixed concurrent funding projection and blocking async-loop row-lock reconciliation; added PostgreSQL concurrency regression coverage. Enforced current domain/cluster nonce verification and bounded auth/config/test-network guards.
- Upgraded vulnerable Python packages; removed unused web packages and patched PostCSS/Sharp/UUID/ESLint. Dependency scans: no known Python/Rust vulnerabilities, three reviewed moderate npm transitive advisories remain. No clean production audit is claimed.
- Latest API suite: 73 passed, one warning; eight actual-validator contract scenarios and six finalized chain/API scenarios passed. Frontend type/lint/build, source checks and separate Devnet SBF build passed.
- Prepared separate Devnet keys, artifact, read-only readiness and guarded deploy/bootstrap tooling. Payer is zero; usable programmatic faucet pools were empty. Actual Devnet deployment/mint/demo are pending funding; Phase 7 is not complete. See `docs/DEVNET_FUNDING.md` and `HANDOFF.md`.

## 2026-11-27 — Phase 6 integration complete

- Added exact finalized payout/refund preparation/reconciliation, integer fee/liability parsing, contributor-PDA checks, canonical recipient metadata, idempotent receipts, audits and durable settlement events. No migration or Rust change.
- Added wallet settlement controls and ATA creation. Added the isolated actual-validator/API driver and explicit local fixture helpers; keys remain in memory.
- Six complete scenarios passed: single/multiple success, failed refunds, rejection, actual verification timeout and labeled admin review. Real balances, 250-bps fees, empty vaults and API/chain terminal states matched; signatures and observed deltas are in `docs/PHASE6_RESULTS.json`.
- Full API regression: 62 passed, zero skips, 545 warnings; migration round trip, Ruff, shell syntax, Python compilation, blockchain TypeScript/format and frontend typecheck/lint/build passed.
- Optional OBS overlay deferred. All five boundary documents updated; stop before Phase 7 for next approval.

## 2026-11-27 — Phase 5 acceptance complete

- Resolved WSL sandbox access using allowed elevated execution and corrected Tesseract English trained-data location. Added a disposable PostgreSQL acceptance harness with shutdown on exit.
- Added five real-screenshot upload/real-worker/PostgreSQL tests, including private results, duplicate rejection and unchanged financial state. Current suite: **49 passed, zero skips, 511 deprecation warnings**; migration upgrade/downgrade/re-upgrade and Ruff lint/format passed.
- Reviewed 15 original/explicitly derived OCR observations at three thresholds: 45 evaluations, no incorrect automatic decisions in this sample. Retain 55 provisionally for local development; production calibration and recording authenticity remain limitations. See `docs/PHASE5_ACCEPTANCE.md` and `docs/PHASE5_THRESHOLD_RESULTS.json`.
- Updated all five boundary documents. Phase 5 is complete; stop and wait for the user's next approval before Phase 6.

## 2026-11-27 — Earlier Phase 5 implementation (superseded by acceptance above)

- Added Alembic `0004_verification`, supported GTA V `RACE_WIN` metadata, expected-player name binding to canonical on-chain rules JSON, private bounded evidence storage, global SHA-256 duplicate rejection, and a PostgreSQL verification queue.
- Added a bounded worker using Tesseract TSV and FFmpeg/FFprobe, conservative result-row matching, uncalibrated OCR score handling, admin manual review, authorized verifier instruction preparation/reconciliation and permissionless timeout/expiry reconciliation. Added browser upload/status, a role-gated admin evidence preview/decision panel, and wallet-signing flows.
- Added upload, worker, rules binding, manual review, verifier, expiry, same-frame OCR and evidence path traversal regression tests. On 2026-11-27, migration downgrade-to-base/fresh-upgrade passed; the then-current API suite passed **43 tests, 361 deprecation warnings** before the latest table-recognition changes; Ruff format/check and web typecheck/lint/build passed in that run. Tesseract/FFmpeg smoke checks used generated synthetic text imagery/video only.
- Added a test-only manifest path for the Anchor suite to retain verifier-success and timeout-expiry quest accounts. The full suite passed **8 scenarios** on a fresh disposable Solana 4.1.2 validator. A local smoke harness reconciled actual finalized verifier signature `4UbRoFPxBSD2cHwV66S22actf3SXeMnmkj5cGzAqdu9ftp7xeciVrWvUjtWJ7d1MidESgx3xNLG7gZd9KoZeT16A` to `verified_success` and expiry signature `4UsBRD8kfAuyLnBDexVPYcqyq8kVZ8ZMAwPsaWVbMJaxXxnTXTdF7ZKKSMC8N19TpKkpVWwjGr8jPRz6pyGThSkA` to `refundable` through the API. The smoke uses seeded development-only API evidence metadata and exports no keys.
- Fixed Tesseract TSV quote handling and added bounded recognition of native GTA V result tables from the pink `POSITION` header and upscaled player-name rows (first five positions only). Added four attributed real screenshots and a five-case acceptance script. With Tesseract 5.5.3.20260724, first place returned `SUCCESS` (80.10), another place returned `FAILURE` (69.18), and wrong-player, mid-race HUD and low-resolution cases returned `MANUAL_REVIEW`. The user confirmed commercial-license authorization for this use.
- Ruff lint/format and Python compilation passed for the changed Python files. The direct real-screenshot script passed. The current real-image PostgreSQL duplicate test and latest full API suite have not been rerun in this session; Windows pytest/DB were unavailable, WSL returned `E_ACCESSDENIED`, and Docker was unavailable. The 55-point threshold remains provisional and needs broader authorized layout review. Phase 5 remains open; do not start Phase 6 until all gates pass and the user approves.

## 2026-11-27 — Phase 4 community interaction

- Added PostgreSQL voting rounds and votes with one changeable vote per authenticated wallet/round, a 60-second server deadline, streamer/coordinator round-start authorization, same-stream composite constraints, and a partial unique index for one open round per stream.
- Added locked/idempotent close with deterministic order (votes, reconciled reward, earliest finalized funding slot with timestamp fallback, quest UUID), durable versioned room events, WebSocket replay by cursor, and REST recovery state.
- Added explicit coordinator-signed `select_quest`/`mark_refundable` and designated-streamer `accept_quest`/`reject_quest` wallet flows. The API verifies the exact instruction, signer, finalized Quest account, mint, state and deadlines before updating its projection. Losing quests remain chain-funded until the coordinator's refundable instruction is finalized.
- Replaced static voting cards with API-backed round status, votes, server countdown, room events and role-aware chain-action controls. Extended the default selection window to leave time for the 60-second vote round and finalized coordinator action.
- Added Alembic `0002_community` and follow-up `0003_funding_slot`; PostgreSQL 18 downgrade to `0001_foundation` and upgrade to head passed. Full API suite: 23 passed, 148 deprecation warnings. Ruff check/format and frontend `pnpm typecheck`, `pnpm lint`, and `pnpm build` passed.
- Phase 4 exit gate passed. Browser Wallet Standard signatures for coordinator/streamer actions were not clicked through because no extension was connected. Phase 5 was subsequently approved and is tracked in the entry above.

## 2026-11-27 — Phase 3 responsive exit checks

- Measured the live room at 1440, 1024, 900, 768, 600, and 390px browser viewports.
- Fixed mobile player sizing, Wallet Adapter button wrapping, and the tablet sidebar/content overlap. Rechecked every viewport; no horizontal overflow remained. The mobile drawer and quest dialog fit at 390px.
- Phase 3 exit criteria passed. The user approved Phase 4, which is now in progress. A browser Wallet Standard extension click-through remains a documented limitation; the source-helper E2E used a disposable localnet signer.

## 2026-11-27 — Phase 3 integration and accessibility follow-up

- Updated `next` and `eslint-config-next` from 15.3.2 to the patched 15.5.29 release; refreshed the pnpm lockfile. Added an explicit output tracing root so Next does not infer the unrelated parent `package-lock.json`.
- Fixed quest-dialog keyboard accessibility: initial focus, Tab/Shift+Tab focus containment, Escape close, and focus restoration to the trigger.
- Exercised the actual `createAndFundQuest` source helper against a disposable localnet signer, deployed Anchor program, PostgreSQL-backed API, and configured stream. Quest creation, finalized funding, and API reconciliation succeeded; the API projects 1,250,000 base units as funded.
- Ran PostgreSQL-focused API integration tests (2 passed), the full API suite (14 passed, 40 warnings), and the local-validator contract suite (7 passed).
- Re-ran frontend typecheck, lint, and production build on Next.js 15.5.29; all passed. Inspected the room and modal at desktop size, and verified modal keyboard behavior. Narrow/tablet viewport checks and a browser Wallet Standard extension transaction remain open, so Phase 3 stays in progress.

## 2026-11-26 — Phase 3 frontend foundation

- Added a Next.js App Router, strict TypeScript, dark gaming design system and responsive stream room with collapsible/mobile navigation, stream placeholder, active quest timeline, quest queue, voting/contribution/create interactions, activity preview and wallet adapter control.
- Added component research in `docs/FRONTEND_COMPONENTS.md`; selected Lucide and Wallet Adapter, deferred extra animation/chart packages. Preview data and pending actions are labeled.
- Added the source-level wallet challenge/signature login flow using Phase 2 auth routes; actual browser/API auth remains unverified.
- Added configurable, explicit-origin credentialed CORS to the FastAPI app for the local web client; a preflight test verifies the configured and rejected origins.
- Adjusted the stream-room sample copy so the room, viewer count, community activity, and API status no longer imply live data or finalized transactions.
- Added wallet-signed `create_quest` and `fund_quest` instruction construction using the Phase 1 discriminators/seeds, signed challenge login, finalized confirmation, and API funding reconciliation. The API now returns a streamer's public wallet and supports same-metadata quest creation retries. Runtime wallet/local-validator flow remains unverified.
- Removed build-time Google Font fetching in favor of system font fallbacks. Recreated the frontend dependencies for Windows pnpm, removed stale broken Linux `sharp` package links from generated `node_modules`, and passed frontend typecheck, lint and production build.
- Added an API CORS test. The API suite reports 12 passed and 2 PostgreSQL integration tests skipped because the test database is not configured; Ruff check/format pass.
- Phase 3 remains open until the full local wallet/API/validator path and responsive browser checks are exercised.
- Re-ran the frontend checks after restoring dependencies from the checked-in lockfile: typecheck, lint, and production build pass on Next.js 15.3.2. API pytest reports 12 passed and 2 PostgreSQL-dependent tests skipped.
- Checked the official Next.js security release and attempted to update Next.js/eslint-config-next to 15.5.29. The ordinary npm registry request returned `ENOTFOUND registry.npmjs.org`; an elevated retry stalled during package resolution. Package manifests and lockfile remain unchanged at 15.3.2. Dependencies were restored from the existing lockfile, and frontend checks passed again.
- Retried with the restored local Next dev server: Codex browser timed out, the Windows browser showed a blank page, and direct no-proxy curl to loopback could not connect from the execution sandbox. Stopped the temporary server. The browser wallet/local-validator/API integration and responsive viewport checks remain unverified.

## 2026-11-26 — Phase 2 backend foundation

- Added a PostgreSQL 18-backed FastAPI service with Alembic migration, wallet Ed25519 challenge/session authentication, viewer/streamer role checks, stream and quest metadata, funding intents and finalized Solana funding reconciliation.
- Pinned Python dependencies in `requirements.txt` and the full Ubuntu `requirements.lock`; documented local setup. Reconciliation validates signer, Anchor instruction/amount, Quest and Contribution PDAs, mint, vault, checked SPL transfer and Quest account data before creating a contribution projection.
- Verified migration upgrade, downgrade and re-upgrade; 13 backend tests and Ruff checks passed. Chain validation tests use synthetic RPC responses; full validator-to-API funding remains for Phase 6. Docker daemon was unavailable, so tests used local Ubuntu PostgreSQL.

## 2026-11-26 — Phase 0 planning

- Inspected an empty Git repository and the Windows development environment.
- Created the product master plan, supporting specifications, implementation checklist, persistent agent instructions, configuration template and handoff.
- Recorded Solana/Anchor candidates and WSL access blocker; no application code or dependency installation was performed.

## 2026-11-26 — Phase 1 blockchain foundation

- Installed and pinned the WSL2 Ubuntu Anchor 1.2.2 / Solana 4.1.2 toolchain, Rust 1.89.0, Node 24.15.0 and pnpm 10.11.0; added Cargo and pnpm lockfiles.
- Added the Anchor escrow program with upgrade-authority config initialization, quest/contribution PDAs, six-decimal classic SPL vault, funding, selection, acceptance/rejection, cancellation, verification, one-time payout, individual refunds, expiry, pause-safe recovery and guarded account closure.
- Added localnet-only SQUSD provisioning scripts and a real local-validator TypeScript integration suite. SBF build, typecheck, formatting, script syntax and seven validator scenarios passed.
- Updated contract, trust, deployment and test documentation. No Devnet deployment, API, database, web app or OCR worker was added.
