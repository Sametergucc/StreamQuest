# Actual Devnet demonstration results

**Date:** 2026-11-27. **Result:** Both real Devnet settlement scenarios passed. An independent finalized-RPC audit also matched both Quest states, zero outstanding liabilities/vaults and all three recipient token deltas. The local application remains running independently at [localhost:3000](http://localhost:3000).

This is a recorded transaction/evidence demonstration using attributed historical screenshots. It does not prove newly captured live gameplay, original capture timestamps, stream continuity or anti-cheat. No timed spoken presentation, video recording or browser-extension signing walkthrough is claimed. Phase 7 remains open for those acceptance checks.

## Public deployment

- Program: [GMQUTTZRxaHwJpcd252iHx3P9eeuXRntP8c2p8vrcNs1](https://explorer.solana.com/address/GMQUTTZRxaHwJpcd252iHx3P9eeuXRntP8c2p8vrcNs1?cluster=devnet).
- SQUSD mint: [CU6VvcwJphoae69GjHiJZVk5APTK5qZosgvsd25RZXAp](https://explorer.solana.com/address/CU6VvcwJphoae69GjHiJZVk5APTK5qZosgvsd25RZXAp?cluster=devnet), initialized with six decimals; valueless test token.
- [Actual deployment transaction](https://explorer.solana.com/tx/2Kpj4Dc6qWHwJ1HPxu3rS66c8s5JYg7hQqj484Y5E8TNFkbkDtT2ZYb3GhkgeLNTU8prRuke8tsNaBNv76vamVND?cluster=devnet).
- Prepared and deployed program bytes matched SHA-256 `ece35255c2b384cec0d19c58f41dac82de98d2b521b423c7a7331b783c3c48dc`.
- Platform fee for these Devnet quests: zero. Historical local regression used 250 basis points and different program/mint IDs.

## Observed settlement

| Operation | Exact token change | Finalized slot | Actual transaction |
| --- | --- | --- | --- |
| Success payout | Streamer +2,000,000 base units (2 SQUSD) | 526985155 | [Payout](https://explorer.solana.com/tx/35uKuDrSc5ZmTpfzAaUes3kVmMm4MXKoTHBcmJrbby2nTpfW21QFwBAbzBFt6T4eEyvky2EbxFqLQKUN2s2tC6DE?cluster=devnet) |
| Failure refund, viewer A | Contributor +1,000,000 base units (1 SQUSD) | 526986246 | [First individual refund](https://explorer.solana.com/tx/2ztgDSA5fi4YtEQPpH43aAe1nhgWCSz3NNXQmMZeaxzX8kzASKnZ2qY6JduyXZ5RoxkDGDy2y4LfPJLJvRJrBRq2?cluster=devnet) |
| Failure refund, viewer B | Contributor +1,000,000 base units (1 SQUSD) | 526986261 | [Second individual refund](https://explorer.solana.com/tx/4jV716sbYnkzxiKgpMjD1Pya6pazF8vCC5gseFax9qbrHwwxEtzj8RdPMVXxT1rMYLKsZYMb5aVqgqM5mWmt9Nq9?cluster=devnet) |

The success quest `FiKGhVLegXaZ4z6RkFwD2DkSEUtr6xSCyjxsmqZq9nYk` is `paid`. The failure quest `HcEQZoR8eS7G5q2An88ceDKq4oQNFrpJMiaa5GsbD84q` is `refunded`. Each received 2,000,000 base units in total contributions; each outstanding liability and final vault balance is zero. API projections matched the actual terminal chain state before the demo services stopped.

## What really ran

The driver authenticated actual test signers through the API, provisioned the intended streamer, created/funded quests on Devnet, reconciled finalized deposits, waited for real 180-second funding and 60-second voting windows, selected the deterministic winner, signed streamer acceptance, uploaded private screenshot evidence, ran the real OCR worker, signed authorized verifier decisions and reconciled real settlement. The success fixture yielded `SUCCESS`; the failure fixture yielded `FAILURE`. Ambiguity was not overridden to force a result.

The API/worker used their own persistent metadata database at `127.0.0.1:55447/streamquest_devnet_demo`. Those temporary demo services stopped on exit, preserving data. The separate localnet application/API/validator remain running; its mint and draft room are described in [LOCAL_APP.md](LOCAL_APP.md) and [the final runtime check](LOCAL_APP_STATUS.json).

## Recovery and observed timing

The first deployment upload hit public RPC limits. Its existing buffer was inspected and completed at a paced rate; two expired-unseen writes were identified before their missing bytes were replaced. Full finalized buffer bytes matched before final deployment. No replacement keys or buffers were fabricated or discarded.

The first success payout remained unseen and the driver stopped. Its legacy receipt lacked expiry height, so read-only inspection observed a new hash after the sender stopped and waited until that newer hash expired, while the original signature stayed absent. The original quest remained verified-success with its full 2-SQUSD vault. Targeted recovery rechecked this proof and completed only the original payout, preserving funding/votes/evidence/verification. The old attempt is retained as `expired_unseen`; the table above lists the actual finalized replacement. Future receipts store blockhash and last-valid height before broadcast, with atomic/fsynced journal updates.

Recorded scenario elapsed times are **1,176,837 ms for success**, including timeout/inspection/recovery, and **264,782 ms for failure**, including real deadlines. These are observed lifecycle durations, not promised network finality or a timed three-minute pitch. Per-transaction observed finality includes client/RPC/polling delay.

## Evidence and next steps

- [Raw completed demo report](DEVNET_DEMO_RESULTS.json): actual signatures, terminal balances, replay disclosure and observed timings.
- [Independent finalized-RPC acceptance](DEVNET_ACCEPTANCE.json): exact recipient deltas and Quest/liability/vault checks.
- [Deployment/readiness](DEVNET_DEPLOYMENT.json), [bootstrap](DEVNET_BOOTSTRAP.json), [buffer recovery](DEVNET_UPLOAD_STATUS.json) and [payout expiry/account inspection](DEVNET_DEMO_RECOVERY.json).
- [Presentation package](PITCH.md) and [three-minute screen plan](DEMO_SCRIPT.md): prepared; actual spoken timing and extension signing remain unchecked.

Do not rerun a funded demo to recreate these receipts. Preserve completed private journals, the pre-recovery backup and all separate signers. A new demonstration requires a deliberately separate run/database/journal; an interrupted operation requires signature/account inspection first. No public web/API hosting or real-value launch is approved by these results.
