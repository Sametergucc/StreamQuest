# StreamQuest presentation package

**Status:** Presentation package updated with completed actual Devnet deployment, SQUSD, payout and both refunds on 2026-11-27. Independent finalized-RPC review passed. No timed spoken rehearsal, video recording or browser-wallet walkthrough has been completed. Phase 7 remains open.

**Presentation mode:** Actual recorded Devnet transactions and attributed historical screenshot replay. Label public transaction screens `DEVNET — RECORDED TRANSACTIONS`. If the running local interface is used as an overview, keep its `LOCALNET` label and identify it as a separate interface walkthrough. No recorded video is available or claimed.

## Three-minute spoken script

The time ranges below are presentation targets. Prepare the result screens before speaking; the actual funding, voting and finality windows take longer than this presentation.

The eight spoken passages contain 332 whitespace-delimited words. This is a planning count; actual spoken duration has not been measured.

### 0:00–0:25 — The creator challenge

<!-- speech:start -->
StreamQuest lets viewers turn a livestream request into a funded creator challenge. A viewer chooses a clear task, the community votes, and the streamer decides whether to attempt it. Our first supported challenge is winning a GTA V race. This presentation uses actual Devnet transactions and historical race-result screenshots.
<!-- speech:end -->

### 0:25–0:55 — Funding with a visible condition

<!-- speech:start -->
Two contributors each funded one SQUSD. SQUSD is a valueless test token. Their contributions entered a program-controlled escrow, with each contribution recorded separately. The backend checks finalized chain accounts and transfers before showing funding as complete. This gives viewers a concrete condition and a traceable deposit for their challenge.
<!-- speech:end -->

### 0:55–1:15 — Community choice

<!-- speech:start -->
The community has a sixty-second voting round. Each authenticated wallet has one changeable vote. Adding funds does not add votes. The server closes the round deterministically, using documented tie breakers. A trusted coordinator then signs the selected quest on chain.
<!-- speech:end -->

### 1:15–1:35 — Streamer acceptance

<!-- speech:start -->
Only the designated streamer can accept the selected quest. The reward and deadlines are recorded on chain. Rejection and timeout paths preserve contributor recovery. The interface follows server and chain state while transactions move toward finality.
<!-- speech:end -->

### 1:35–2:10 — Evidence and verification

<!-- speech:start -->
For this demonstration, we replay attributed historical race-result screenshots. The worker reads supported leaderboard rows and checks the expected player and result. Ambiguous evidence goes to manual review. The OCR score is provisional, and a screenshot does not establish authentic live gameplay. An authorized verifier must sign the result before escrow can be released.
<!-- speech:end -->

### 2:10–2:30 — Successful settlement

<!-- speech:start -->
The Devnet success paid two SQUSD to the streamer, with the demo fee configured to zero. The escrow balance reached zero. The report links the finalized transaction and exact token balance changes, independently checked against the public chain.
<!-- speech:end -->

### 2:30–2:50 — Individual refunds

<!-- speech:start -->
In the failed scenario, each contributor signed a separate refund claim and recovered their original one SQUSD. The final API state is refunded, and the vault is empty. Rejection, expiry and a labeled operator-review path also passed local integration scenarios.
<!-- speech:end -->

### 2:50–3:00 — Current limits and next delivery

<!-- speech:start -->
Voting, coordination and verification have disclosed trust limits. The contract is unaudited. Devnet deployment and SQUSD bootstrap passed. Public settlement passed; the timed pitch remains pending.
<!-- speech:end -->

## Screens and evidence

| Segment | Material to prepare | Source and scope |
| --- | --- | --- |
| Opening | Running local stream room as a separately labeled LOCALNET interface overview | The actual draft has no live broadcast. The public transaction demonstration uses DEVNET screens and reports. |
| Funding and vote | Actual Devnet report and source-flow explanation | [Completed Devnet report](DEVNET_DEMO_RESULTS.json) and [observed workflow](DEVNET_DEMO.md). A source explanation does not prove a browser extension was clicked. |
| Evidence | Attributed screenshot and observed adapter limitations | [Phase 5 acceptance](PHASE5_ACCEPTANCE.md) and [verification design](AI_VERIFICATION.md). Label historical screenshot replay. |
| Success | `success`: streamer `2000000`, fee `0`, vault/liability `0` base units | [Actual receipt links](DEVNET_DEMO.md) and [independent acceptance](DEVNET_ACCEPTANCE.json). Six decimals; this Devnet fee is zero. |
| Failure | `failure`: two refunds of `1000000`, terminal `refunded`, vault/liability `0` | Same actual public report and receipt links. Each contributor signed their own claim. |
| Closing | Trust disclosure and deferred Devnet status | [Security review](PHASE7_SECURITY_REVIEW.md), [funding continuation](DEVNET_FUNDING.md) and [actual last readiness query](DEVNET_DEPLOYMENT.json). |

The actual Devnet results use public Explorer links. Historical [local fallback receipts](LOCAL_DEMO_RECEIPTS.md) belong to a separate ledger and used a 250-bps fee; do not mix their 1.95-SQUSD payout with this zero-fee 2-SQUSD Devnet payout. The success lifecycle took 1,176,837 ms including a stopped/inspected/expired payout recovery; failure took 264,782 ms including real deadlines. These are observed lifecycle times, not a normal finality benchmark or a completed three-minute performance.

## Rehearsal procedure

1. Open the completed Devnet report, public receipt links and fixture acceptance document before speaking. Keep private key/evidence directories and environment files off screen. Label any local interface overview separately.
2. Read only the spoken passages with a stopwatch. Record the actual duration and any omitted segment in the rehearsal record below. Word count and planned cue times are estimates, not a completed rehearsal.
3. Confirm the network label stays visible. Use real report values for payout/refunds and explicitly label any recording excerpts. Do not shorten or backdate the underlying sixty-second voting round.
4. Prepare answers to the questions below. Complete a browser-extension walkthrough separately with a real supported test wallet before claiming that verification.
5. Use the actual public receipts and amounts in this package. Record the measured spoken duration; correct the script after rehearsal without changing underlying transaction history, deadlines or evidence labels.

| Rehearsal record | Current result |
| --- | --- |
| Spoken script prepared | Yes |
| Actual spoken duration | Not measured |
| Timed rehearsal completed | No |
| Video recorded | No |
| Browser-extension signing checked | No |
| Devnet demonstration completed | Yes — both scenarios and independent finalized-RPC checks passed |

## Judge questions

**Why put escrow on Solana?** The program records custody, fixed settlement recipients, contribution liabilities and claim state. The application independently checks finalized transfers before projecting financial success.

**What does the verifier establish?** It applies a narrow `RACE_WIN` rule to provided evidence. The supported screenshot sample is small, OCR scores are not statistically calibrated, and original stream authenticity, continuity and anti-cheat remain unverified. An authorized verifier is trusted to attest the result.

**Can the coordinator cheat?** The official API enforces the vote winner, but the program does not store stream/round identity or vote counts. A malicious coordinator can bypass that API, select multiple quests or mark the rightful winner refundable. Disclose this trust boundary together with upgrade-authority trust.

**How do refunds work?** Eligible contributors sign their own claims against recorded contribution amounts. Failure, rejection and permissionless deadline recovery are covered by local tests. Known uncertain transaction signatures must be inspected before retrying.

**What happens if a payment is uncertain?** The driver stops and preserves its known signature. Inspect actual transaction/account state and prove expiry before considering a replacement. The observed success recovery retained the original funded quest and its vote/evidence/verification history; exact finalized balances and receipts were independently checked.

**Does one wallet mean one person?** No. Wallet voting is Sybil-prone. The MVP has one changeable vote per authenticated wallet and does not claim identity-based fairness.

**Is the prototype publicly deployed or ready for real money?** The contract and SQUSD test mint are deployed on Devnet; both public settlement scenarios passed. Web/API hosting remains local. No mainnet assets or real USDC are used. Independent audit, public hosting controls, broader gameplay calibration and operational hardening remain outstanding.

**What was tested?** The prior release run recorded 73 API tests, eight actual local-validator contract scenarios and six finalized chain/API scenarios. Actual Devnet success/refunds then passed independent finalized-RPC state/transfer checks. Three moderate npm advisories remain documented. Preparing this script does not perform a timed presentation or browser-extension acceptance.
