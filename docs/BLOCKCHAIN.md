# Solana and Anchor contract specification

**Phase 1 implementation:** Anchor `streamquest` is built for a real local validator; Devnet deployment is reserved for Phase 7. Token is classic SPL SQUSD, 6 decimals, no monetary value. The program holds custody. No arbitrary admin withdrawal.

## Accounts and derivation

| Account | Seeds | Important fields |
|---|---|---|
| PlatformConfig | `['config']` | admin, authorized verifier, coordinator, fee recipient, fee bps, supported mint, paused, bump |
| Quest | `['quest', creator_pubkey, quest_id_le_bytes]` | creator, streamer, verifier, mint, rules/evidence hashes, total funded, outstanding liability, open contribution count, fee snapshot, deadlines, status, bump |
| Contribution | `['contribution', quest_pubkey, contributor_pubkey]` | quest, contributor, cumulative amount, refunded, bump |
| Escrow vault | Associated token account of Quest PDA for supported mint | Quest PDA token authority; one mint |

`quest_id` is a creator-scoped `u64`, encoded little endian. Quest stores a caller-supplied 32-byte rules hash; canonical serialization and hash validation belong to the backend in Phase 2. The contract rejects an all-zero hash. Amounts are `u64` base units with checked addition/subtraction; 1 SQUSD = 1,000,000 units. Fee bps defaults 0, is bounded 0–1,000, and snapshots at creation. Fee calculation uses a `u128` intermediate and deterministic floor; streamer receives the remainder. Nonzero fees are not exercised by the current test suite.

## Instruction contract

| Instruction | Required guard/effect |
|---|---|
| `initialize_config` | Single PDA initialization by the deployed program's upgrade authority; six-decimal mint and fee constraints |
| `create_quest` | Creator signer; unique ID, immutable rules/streamer/mint and bounded future deadlines; no voting eligibility yet |
| `fund_quest` | Contributor signer; supported mint/account owner; positive amount; eligible before funding deadline; token CPI into vault; create/update contribution |
| `select_quest` | Coordinator signer marks a funded quest selected after funding deadline and before selection deadline; votes remain unverified on-chain |
| `accept_quest` | Streamer signer after selection and before acceptance deadline; funding is already frozen |
| `reject_quest` | Streamer signer, eligible pre-acceptance; mark refundable |
| `cancel_quest` | Creator before funding deadline while created/funded; mark refundable |
| `submit_verification` | Authorized verifier only; accepted quest and within verification deadline; bind evidence hash and success/failure; no arbitrary destination |
| `settle_success` | Verified success only; one CPI payout to designated streamer ATA and configured fee recipient ATA; transition paid |
| `mark_refundable` | Coordinator signer marks a nonselected funded candidate refundable after funding closes |
| `claim_refund` | Contributor signer, matching PDA, positive unclaimed amount, refundable quest; transfer own amount and mark claimed atomically |
| `expire_quest` | Permissionless recovery: unselected quest after selection deadline, selected quest after acceptance deadline, accepted quest after verification deadline |
| `close_contribution` / `close_quest` | Contributor receives contribution rent after payout or own refund; creator receives quest/vault rent only when liabilities and open contribution count reach zero |

The coordinator is an on-chain signer recorded in immutable config, not an off-chain signed message. This avoids replay of a detached authorization. It may select a funded quest or mark one refundable within the deadline rules. It cannot redirect tokens. The program does not know stream/round IDs or verify vote counts; the Phase 4 API constrains its official winner/refund path and one active quest per stream. A malicious coordinator can bypass the API and select multiple quests or refund a rightful winner, so this remains a documented trust limitation. Manual review is off-chain; accepted funds become permissionlessly refundable after the on-chain verification deadline. The trusted verifier attests that completion occurred before the challenge deadline; the program cannot inspect footage or its timestamps. Pause blocks new quests/funding, not claims or expiry. Upgrade authority controls initial configuration and remains a disclosed trust point.

## Financial invariants

1. Vault balance equals unpaid funded liabilities in program-mediated flows; unsolicited direct SPL transfers can create surplus and block closure.
2. `total_funded` is cumulative; `outstanding_liability` falls on each refund or once on payout. `open_contributions` prevents premature quest closure.
3. Exactly one terminal financial path: success payout or refundable claims.
4. A payout reaches only snapshotted streamer/fee accounts. A claim reaches only the contributor's mint-matching token account.
5. No instruction makes funds irrecoverable after a finite deadline, even under pause or verifier outage.

The original Phase 1 suite passed seven local-validator scenarios covering multiple contributors, repeated funding, wrong mint, wrong selection/streamer/verifier signer, duplicate payout/refund, refunds while paused, creator cancellation, streamer rejection, coordinator nonwinner refund and permissionless expiry. The Phase 5 extension adds and passes an accepted-quest verification-timeout expiry/refund scenario; the full suite now passes eight scenarios on a disposable Solana 4.1.2 validator. Additional adversarial scenarios, including overflow, nonzero fees and broader account substitution, remain for later security hardening before Devnet. Never claim a contract audit. Solana's [official installation guide](https://solana.com/docs/intro/installation) requires WSL on Windows; Anchor [toolchain configuration](https://www.anchor-lang.com/docs/references/anchor-toml) and [AVM](https://www.anchor-lang.com/docs/references/avm) support the now locally built Anchor 1.2.2 / Solana 4.1.2 pair. [Solana upgrade status](https://solana.com/upgrades) reports Alpenglow active; measure actual Devnet latency and use finalized settlement.
