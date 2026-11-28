# Security and trust model

This is a planning threat model, not an audit. Only valueless test assets are permitted in the MVP. Wallet connection is not authentication: use a domain/cluster-bound nonce, wallet signature, short expiry, single consumption and HttpOnly session. Never request, store or log seed phrases/private keys.

| Threat | Required control and test |
|---|---|
| Unauthorized escrow movement | Fixed streamer and fee recipients, Anchor signer/PDA/mint/authority constraints; wrong-account and wrong-signer tests |
| Config front-run | `initialize_config` checks the executable program, ProgramData link and upgrade authority signer; outsider initialization test |
| Duplicate payout or refund | Terminal state and refunded flag set atomically; repeat-call tests |
| Funds trapped by outage or pause | Permissionless deadline expiry, contributor-signed claims and pause exemption for recovery; funded-expiry and paused-refund tests |
| Wrong/fake transaction report | Server reads finalized instruction, accounts, amount, mint, program and signature; duplicate/reorg/RPC failure tests |
| Off-chain selection abuse | Phase 4 API binds official coordinator actions to the closed round winner and audits finalized actions; Anchor still permits a malicious coordinator to bypass the API, select multiple quests, or refund a rightful winner; streamer signs acceptance |
| Sybil or ballot stuffing | Wallet auth, one vote per round, rate limit; disclose wallet Sybil limit |
| Altered/reused evidence | Private storage, content hash, session/time binding, duplicate check, multi-frame review; adversarial fixtures |
| XSS/IDOR/upload abuse | Escaping, object-level authorization, content inspection, bounded media, CORS, quotas, admin RBAC |

Protect verifier/coordinator/admin keys outside source control and frontend bundles; use environment paths and least privilege. Admin cannot withdraw escrow. Record who submitted each verification, evidence hash, decision, transaction and contract/program version. Pin dependencies, run static checks and review upgrade authority before Devnet. Fail closed on unknown chain state; do not auto-retry uncertain transfers. Distinguish failed challenge from insufficient evidence. Moderation permits approved templates only and excludes dangerous/abusive requests and betting.

Phase 1 trust limit remains after Phase 4: the coordinator signs selection/refundable transitions but the program does not store stream/round IDs or independently count votes. The API constrains its official action path, audits finalized actions and surfaces the trust limit, but a malicious coordinator can bypass the API, select multiple candidates for a stream or refund the rightful winner. The verifier attests that evidence belongs to the session and meets the completion deadline; the program cannot independently verify footage or capture time. A third party can transfer tokens directly to an escrow ATA; surplus is not an accounted contribution and prevents `close_quest` until a future, carefully designed recovery path exists. This does not block tracked payout/refund liabilities.

Trust disclosure must appear in product and demo: voting is PostgreSQL-based; coordinator/verifier are trusted; wallet voting does not solve Sybil identity; footage can be manipulated; evidence hash proves later integrity only; unaudited contract; valueless test token; Devnet SOL may be needed for fees; program upgrade authority is a trust point.

Phase 6 payout/refund reconciliation additionally checks exact ordered Anchor accounts and the multiset of inner `transferChecked` destinations and integer amounts, including nonzero fees. Refund preparation and reconciliation read the contributor PDA's original amount and refunded flag; authenticated actor and transaction signer must match the contributor. Payout recipients come only from finalized Quest/config data. Missing finalized transactions stay pending, and clients with a known signature check that signature rather than resubmitting. Quest row locks, unique signatures, audits and durable room events make projection retries idempotent. The local integration driver uses operator role provisioning for disposable wallets but never seeds funded balances, votes, OCR decisions or financial success in the database.
