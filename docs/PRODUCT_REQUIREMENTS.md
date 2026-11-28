# Product requirements

The [master plan](../PROJECT_MASTER_PLAN.md) defines scope and phase gates. StreamQuest is a creator-challenge layer for existing livestreams, starting with GTA V `RACE_WIN` and valueless SQUSD.

## User stories and acceptance

| Role | Story | Acceptance |
|---|---|---|
| Viewer | Create an approved quest and fund it | Unfunded drafts cannot vote; confirmed chain vault and contributor account match displayed amount |
| Viewer | Vote and change choice | Exactly one active vote per wallet/round; changes close at server deadline; money gives no extra vote |
| Supporter | Add to reward | Multiple contributors and repeat deposits are accurately aggregated in integer units |
| Streamer | Accept or reject the winner | Only designated signer can act; acceptance freezes funding; rejection enables claims |
| Verifier | Inspect evidence | Structured observations and deterministic rules; uncertainty routes to review |
| Contributor | Recover failed funds | Original contributor claims at most once, independent of other contributors |
| Admin | Review jobs | Role-bound access, audit log, no arbitrary vault withdrawal |

Default round length is 60 seconds. The winner order is votes descending, funded amount descending, first funded time ascending, quest UUID ascending. Non-winners become refundable after close. Only one active quest per stream. Quest templates are approved, machine-verifiable rules, never open natural-language auto-payment. Initial token fee is zero and snapshot at quest creation. No outcome-based viewer reward, betting or random prize. Detailed journeys are in the master plan.

## Quality and disclosure

Every financial action shows wallet-signing, submission and finalization states, a real signature, errors and a safe recovery path. Public UI labels SQUSD as a valueless test token and voting/verifier trust assumptions. Responsive layout, accessible input and no fabricated activity are release gates. Route inventory is in `DESIGN_SYSTEM.md`.
