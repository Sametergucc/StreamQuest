# StreamQuest tasks

**Current phase:** Phases 0–6 complete. Phase 7 is approved and in progress. Devnet deployment, test mint, payout and refund demonstration have passed. The timed spoken rehearsal and browser-extension signing acceptance remain open. The prior local release regression passed 73 API tests (one warning), eight actual-validator contract scenarios and six finalized validator/API scenarios.

## Phase 0 — Planning

- [x] Inspect repository and installed development tools; record WSL access issue.
- [x] Write the master plan and supporting product/technical documents.
- [x] Define architecture, data/API/event contracts, state transitions, security and test gates.
- [x] Choose candidate dependency strategy from official sources and mark unverified compatibility.
- [x] Create README, AGENTS, TASKS, CHANGELOG, `.env.example`, `.gitignore`, and HANDOFF.
- [x] Review file inventory and internal links; record document validation result in HANDOFF.

## Phase 1 — Blockchain foundation (complete)

- [x] Verify WSL2 Ubuntu access and Anchor/Agave compatibility with AVM; pin exact versions and lockfiles. **Evidence:** Anchor 1.2.2, Solana 4.1.2, SBF build and local validator run.
- [x] Scaffold Anchor `streamquest`; implement config, quest, contribution PDAs and classic SPL vault. **Evidence:** deterministic seeds, upgrade-authority initialization and key owner/mint/signature constraints exercised.
- [x] Create local SQUSD mint and dev-only minting tool. **Evidence:** test fixture created a 6-decimal mint and funded two wallet accounts; scripts are localnet-only and syntax checked.
- [x] Implement funding, acceptance/rejection/cancel/expiry, verifier result, payout and individual claimable refunds. **Evidence:** positive recovery paths exercised; additional timeout/overflow adversarial tests remain release hardening.
- [x] Run local-validator positive/negative tests. **Evidence:** 7 passing; real deposit, multi-contributor payout, failure/cancel/rejection/nonwinner/expiry refunds, duplicate/unauthorized/wrong-mint rejection; signatures and balances in `HANDOFF.md`.

## Phase 2 — Backend foundation (complete)

- [x] FastAPI/Pydantic/SQLAlchemy/Alembic, Phase 2 PostgreSQL schema and migration. **Evidence:** PostgreSQL 18 upgrade, downgrade and re-upgrade passed; implemented uniqueness, FK, amount, role and status constraints. Remaining planned tables belong to later phases.
- [x] Wallet nonce/signature authentication and role checks. **Evidence:** domain/cluster-bound Ed25519 challenge, expiry, replay and wrong signer tests; hashed server-side session and viewer default role.
- [x] Stream/quest metadata and finalized funding reconciliation. **Evidence:** runtime RPC checks program instruction, signer, mint, amount, PDAs, vault, SPL transfer and Quest account; synthetic-RPC negative tests and PostgreSQL idempotency test passed. A single quest create/fund/reconcile path was additionally exercised in Phase 3; Phase 6 still covers the broader settlement scenarios.

## Phase 3 — Frontend foundation (complete)

- [x] Apply the Next.js security patch to 15.5.29 and rerun frontend checks. **Evidence:** `next` and `eslint-config-next` updated with pnpm; typecheck, lint, and production build pass on Next.js 15.5.29.
- [x] Next.js strict TS design system and responsive stream room source. **Evidence:** desktop/mobile layouts, semantic controls and responsive viewport checks at six widths; no horizontal overflow after fixes.
- [x] Implement and exercise wallet challenge, Anchor `create_quest` and `fund_quest`, finalized confirmation, and API funding reconciliation. **Evidence:** `apps/web/src/lib/quest-transactions.ts` uses Phase 1 PDA seeds/discriminators and Phase 2 request/response shapes; a disposable signer completed the flow against the local validator/API. Browser extension UI remains a separate open check below.
- [x] Configure explicit-origin credentialed CORS. **Evidence:** an API test confirms the configured origin receives credential support and an unconfigured origin does not.
- [x] Verify idempotent quest metadata retry against PostgreSQL. **Evidence:** PostgreSQL-focused integration cases passed (2 passed); full API suite passed 14 tests.
- [x] Run `pnpm typecheck`, `pnpm lint`, `pnpm build`. **Evidence:** all pass in Windows pnpm 10.11.0 on patched Next.js 15.5.29 after restoring platform-specific package links.
- [x] Verify source wallet/API/create/fund/reconcile flow against the local validator, PostgreSQL API, disposable test wallet, and matching `NEXT_PUBLIC_STREAM_ID`. **Evidence:** the actual `createAndFundQuest` helper completed challenge auth, Anchor quest creation, funding, finalized confirmation, and API reconciliation on localnet; API quest projection is funded for 1,250,000 base units. This used a disposable signer and does not verify an installed wallet extension's browser UI.
- [x] Check quest dialog keyboard behavior in the browser. **Evidence:** focus enters the dialog, Tab and Shift+Tab remain inside, Escape closes it, and focus returns to the launch button.
- [x] Verify responsive behavior at desktop, tablet, and mobile viewport widths, including modal and navigation layout. **Evidence:** browser viewport checks at 1440×900, 1024×768, 900×900, 768×1024, 600×900, and 390×844 showed no horizontal overflow. Fixed the 390px player sizing and wallet button, and the tablet sidebar/content overlap. Mobile drawer and quest dialog fit at 390px.

## Phase 4 — Community interaction (complete)

- [x] One vote per authenticated wallet per 60-second round, vote changes, deterministic atomic close and live room events. **Evidence:** PostgreSQL unique constraint and stream/round row locks; deadline and vote-change tests; tie order by votes/reward/finalized first-funding slot (timestamp fallback)/quest-ID; concurrent close test; durable WebSocket cursor replay and REST state recovery. Full API suite: 23 passed.
- [x] Selected quest authorization, streamer accept/reject and countdown. **Evidence:** only closed-round winner can be selected; only finalized on-chain selected winner can be accepted/rejected by its designated streamer before the chain deadline. Coordinator/streamer instructions, signer, mint, finalized account status and deadlines verified by synthetic-RPC tests. UI builds; browser Wallet Standard signature flow remains unverified without a connected extension.

**Phase 4 exit:** Alembic chain through `0003_funding_slot` downgraded to `0001_foundation` and upgraded to head on PostgreSQL 18; API suite 23 passed (148 deprecation warnings); Ruff check/format, frontend typecheck/lint/build passed. See `HANDOFF.md` and `docs/TESTING.md`.

## Phase 5 — AI verification

- [x] Add bounded, private PNG/JPEG/WebP/MP4/WebM upload and storage, SHA-256 duplicate protection, capture/deadline checks, and migration `0004_verification`. **Evidence:** upload/download/authorization/duplicate tests passed in the earlier suite; migration downgraded to base and freshly upgraded to head. The real-screenshot duplicate test also passed in the current 49-test suite.
- [x] Add PostgreSQL worker queue, bounded Tesseract/FFmpeg processing and conservative GTA V `RACE_WIN` adapter. **Evidence:** Tesseract smoke tests on synthetic text images, synthetic video frame extraction, deterministic success/failure/review unit tests; these are tool tests, not GTA gameplay fixture acceptance.
- [x] Add admin review, configured verifier instruction preparation/reconciliation, timeout expiry preparation/reconciliation, browser evidence upload/status, role-gated private evidence review UI, and wallet-signing source flow. **Evidence:** the earlier API suite passed 43 tests before the latest OCR changes; web typecheck/lint/build passed in that run. The API's RPC-chain assertions are synthetic fixtures.
- [x] Run the Anchor verifier, payout/refund and accepted-verification-timeout cases against a disposable local validator. **Evidence:** full suite passed 8 scenarios with actual transactions on Solana 4.1.2; an end-to-end API reconciliation run is recorded below.
- [x] Evaluate real GTA V fixtures and review the threshold. **Evidence:** five real screenshot adapter cases and five upload/real-worker/PostgreSQL cases passed, including duplicate HTTP 409. Fifteen original/derived-resolution OCR observations at thresholds 55/65/75 yielded 45 evaluations and zero incorrect automatic outcomes. Retain 55 provisionally for local development; statistical calibration remains a release limitation. See `docs/PHASE5_ACCEPTANCE.md`.
- [x] Reconcile actual local-validator verifier-success and permissionless expiry transactions through the API. **Evidence:** verifier signature `4UbRoFPxBSD2cHwV66S22actf3SXeMnmkj5cGzAqdu9ftp7xeciVrWvUjtWJ7d1MidESgx3xNLG7gZd9KoZeT16A` finalized to `verified_success` at slot 440; expiry signature `4UsBRD8kfAuyLnBDexVPYcqyq8kVZ8ZMAwPsaWVbMJaxXxnTXTdF7ZKKSMC8N19TpKkpVWwjGr8jPRz6pyGThSkA` finalized to `refundable` at slot 705. The smoke harness exports no private keys and seeds development-only API evidence/job metadata, so it does not count as gameplay fixture validation.
- [x] Close Phase 5 with fixture outcomes, confidence limitations, actual local-chain signatures and current test results recorded. **Evidence:** 49 API tests passed, zero skipped, 511 warnings; all five phase-boundary documents updated. Stop before Phase 6 and await approval.

## Phase 6 — Integration

- [x] End-to-end single/multiple contributor success, failure/refund, rejection, expiry and review. **Evidence:** six complete actual local-validator/API scenarios passed in the composite harness, real nonzero fee/contributor deltas, empty vaults and matching terminal projections. See `docs/PHASE6_RESULTS.json`.
- Optional OBS overlay deferred; it is not required for the Phase 6 exit gate.

## Phase 7 — Test, Devnet and demo

- [x] Run local release checks and review findings. **Evidence:** 73 API tests passed (zero skips, one warning), eight actual-validator contract scenarios and six finalized validator/API scenarios passed. Migration round trip, frontend typecheck/lint/build, Rust/TypeScript format/type checks, Ruff, secret heuristic and separate Devnet SBF build passed. Python/Rust scans found no known vulnerabilities; three moderate npm transitive advisories are reviewed demo-only exceptions, not an all-clear audit. See `docs/PHASE7_SECURITY_REVIEW.md`.
- [x] Launch the local application. **Evidence:** frontend HTTP 200, API ready, actual local mint/config/signed draft stream, browser room data and wallet modal checked. Persistent background restart reuses the same metadata. See `docs/LOCAL_APP.md`; extension signing remains separate.
- [x] Fund the existing Devnet payer. **Evidence:** actual finalized RPC balance was 20,000,000,000 lamports before deployment. Earlier zero-balance/faucet notes below are historical.
- [x] Complete the resumed Devnet deployment and bootstrap. **Evidence:** the original buffer was recovered and finalized byte hash matched; actual executable ProgramData matches the prepared artifact. Real deployment signature, initialized six-decimal SQUSD mint and separate actor/config receipts are in `DEVNET_DEPLOYMENT.json` / `DEVNET_BOOTSTRAP.json`. Public success/refund demonstration remains a separate gate below.
- [x] Prepare and update the presentation with actual Devnet evidence. **Evidence:** `docs/PITCH.md` contains eight spoken passages/332 words, public receipt cues, exact observed zero-fee settlement amounts, judge questions and rehearsal procedure. Preparation is complete; a timed performance is not claimed.
- [ ] Perform and time the spoken rehearsal. Record the actual duration, network label and trust disclosures using the actual Devnet receipts and the documented historical screenshot replay.
- [x] Execute both settlement scenarios on Devnet and review public receipts. **Evidence:** actual 2-SQUSD payout and two separate 1-SQUSD refunds; both Quest states match the API, both vaults and liabilities are zero. Independent finalized-RPC transaction/meta/account audit passed. See `docs/DEVNET_DEMO.md`, `DEVNET_DEMO_RESULTS.json` and `DEVNET_ACCEPTANCE.json`.
- [ ] Complete browser-extension message/transaction signing verification. The local empty-wallet modal was checked; extension signing remains an explicit manual acceptance item.
- [x] Adapt the supplied Orbit design to the existing room. The local browser verified card navigation, search, quest dialog, wallet selector, and responsive layout down to 320 px. TypeScript, lint, and production build passed.
- [x] Add the welcome page with the supplied day and night footage, a concise quest explanation, and an entry link. Browser verification followed `/` to `/enter` and then to the existing `/room`.
- [x] Replace temporary entry with the Phantom-inspired game gallery and GTA VI in the featured position. Each title links to its broadcast directory and creator publishing form.
- [x] Add game-filtered room listing, validated Twitch and YouTube sources, owner-only closing, and playback links. Keep the legacy GTA V room and scope race quests to GTA V.
- [x] Enable local creator onboarding as part of the first valid signed room submission. Keep operator assignment on Devnet and show an actionable access error when onboarding is unavailable.
- [x] Add under-video reward and wallet controls to GTA V broadcasts. Show the real challenge queue, voting timer, counts, and vote buttons in an expandable panel that stays with the player in fullscreen.
- [x] Apply the supplied Kinetic Grid to the game selection screen behind the existing controls and artwork.
- [x] Extend video challenge controls to GTA VI and the other games. Save signed community proposals and votes, label suggested amounts, and show the community pick in the fullscreen panel.
- [x] Use white liquid glass in watch rooms and present owner-only decision controls alongside viewer proposal and vote controls.
- [x] Restore Twitch and YouTube player fullscreen permissions and place the StreamQuest fullscreen action over the video. Verify the challenge panel while the player fills the screen.
- [x] Use the supplied StreamQuest logo on the welcome, game and room navigation. Apply white Liquid Glass to the welcome page and check the welcome-to-gallery flow on desktop and the layout at 320 px.
- [x] Keep the movable and resizable challenge panel in room fullscreen. Move challenge entry and wallet selection into the panel and preserve the draft across fullscreen changes.
- [x] Store optional community rules and bind additional GTA V race conditions to the on-chain rules hash. Require authorized manual review for additional race conditions.
- [x] Introduce all games on the welcome page and add scroll-linked motion with a static reduced-motion layout.
- [x] Add the dusk sky, scroll-linked clouds and staggered quest cards to the welcome page. The build contains the sky, all three cards, the section links and reduced-motion rules.
- [x] Adapt the supplied scroll timeline to the welcome page’s three quest steps. Keep the sky, add a progress line and markers, and stack cards on mobile.
- [x] Route former standalone quest-room links to the gallery. Keep GTA V quests in their broadcast rooms and give the fullscreen control an accessible icon-only appearance.
- [x] Implement and verify SOL test rewards on an isolated local validator. The six finalized API/chain scenarios and the wrapped SOL redemption passed. The eight SQUSD contract regressions also passed.
- [x] Deploy and initialize the separately approved SOL program on public Devnet. Verify finalized byte equality and native mint configuration against the isolated artifact and bootstrap receipts.
- [x] Verify the SOL settlement scenarios and expose the separate local Devnet preview. Independently checked the 0.002 SOL payout, the two 0.001 SOL refunds, native SOL redemption and both empty vaults. The recorded test room runs at port 3001. See `docs/DEVNET_SOL.md`.
- [x] Add three verified Twitch channel picks to each of the six game directories. Render one official player on selection and link to the live category. The component checks covered all six categories, and the local GTA VI browser check covered player rendering, switching, and closing.
- [x] Deploy the requested Vercel discovery preview and verify its URL without login. One home, one gallery and six game page checks passed as a guest. Cloud room publishing, funding, vote and verification flows require a public API and worker.
- [x] Add the public watch-room form and shareable playback link to all six preview game categories. Verified Twitch and YouTube watch routes and invalid-provider rejection on Vercel. Verified the forms and YouTube watch route on the stable public alias.

**Completed demo:** `blockchain/scripts/devnet-demo.sh` / `devnet-demo.ts` completed both actual Devnet scenarios. The completed private journal blocks another funded run. A safely stopped unseen payout was inspected, allowed to expire and recovered against the existing quest. Public results and independent RPC acceptance are recorded. OCR uses explicitly labeled historical screenshot replay; no new gameplay authenticity is claimed.

**Funding history:** the payer was initially empty and the user encountered faucet limits. The user later supplied 20 Devnet SOL, which was verified before deployment. Funding, recovered deployment and SQUSD bootstrap are now complete. No additional funding or new phase approval is requested.

**Current work order:** Local application startup and public Devnet technical gates have passed. Keep the local services running and preserve all completed journals/receipts. Presentation preparation is complete; actual spoken timing and browser-extension verification remain unchecked. Phase 7 remains in progress; do not start another development phase.

**Recovery history:** The original buffer was consumed by successful deployment. Preserve upload/final-attempt/demo journals and keys. Do not re-run fresh deployment or an uploader against the completed executable. Read `HANDOFF.md` before continuing an interrupted demo.
