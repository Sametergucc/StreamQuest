# Three-minute hackathon demonstration script

**Work order:** Actual Devnet deployment, SQUSD bootstrap, success payout and two individual refunds passed independent finalized-RPC review. This file is the screen plan for a presentation that has not yet been timed/performed. [PITCH.md](PITCH.md) contains the spoken script updated with actual public receipts; [DEVNET_DEMO.md](DEVNET_DEMO.md) contains the evidence and timings.

**Preconditions:** Review `DEVNET_DEPLOYMENT.json`, `DEVNET_BOOTSTRAP.json`, `DEVNET_DEMO_RESULTS.json` and `DEVNET_ACCEPTANCE.json`. The amounts below were observed on Devnet. A local interface overview must retain its LOCALNET badge and be identified separately from public transaction screens. Real voting/finality windows were longer than the presentation plan; no recorded video or timed performance exists yet.

| Time | On screen | Narration |
|---|---|---|
| 0:00–0:25 | Stream room with community queue | Viewers usually watch or donate without a transparent condition. StreamQuest makes a clear creator challenge with a conditional reward. |
| 0:25–0:55 | Viewer A creates `RACE_WIN`, funds 1 SQUSD | This is a valueless Devnet test token. The real deposit is held by a Solana program, and we show the transaction signature. |
| 0:55–1:15 | Viewer B adds 1 SQUSD and votes | Funding and votes are separate. One wallet gets one changeable vote per round. Voting is off-chain. |
| 1:15–1:35 | Winner and streamer acceptance | The winner is chosen deterministically. The designated streamer accepts and the reward freezes. |
| 1:35–2:10 | Attributed historical result screenshot replay, OCR observations, result | The trusted verifier extracts a first-place result and checks fixed rules. Unclear evidence goes to review. This screenshot does not prove original gameplay timing or authenticity. |
| 2:10–2:30 | Payout and Explorer link | The actual zero-fee Devnet demo paid 2 SQUSD to the streamer. Show its finalized transaction. |
| 2:30–2:50 | Failing fixture and two refund claims | A failed quest lets each contributor reclaim exactly their own original amount. |
| 2:50–3:00 | Trust/roadmap slide | Program custody, off-chain voting, trusted verifier, no audit or real money. Future: more games including GTA VI after evidence, OBS and faster payments. |

If live GTA footage or permitted embed is unavailable, use clearly labeled prerecorded evidence; blockchain actions must remain real. Keep a local-validator fallback only if Devnet is unavailable and label the network honestly. Prepare both success and failure paths before demo day.

The completed `blockchain/scripts/devnet-demo.sh` used real 180-second funding and 60-second voting windows per scenario, plus network finality. The report records 1,176,837 ms for success including inspected payout recovery and 264,782 ms for failure. Show actual stored receipts; any later recording excerpts need clear labels. Do not backdate clocks or imply the whole lifecycle takes three minutes. The report distinguishes screenshot replay-window timestamps from unverified original capture times; observed finality includes RPC/polling delay. A browser-extension walkthrough and timed rehearsal remain pending.

Public proof: [payout](https://explorer.solana.com/tx/35uKuDrSc5ZmTpfzAaUes3kVmMm4MXKoTHBcmJrbby2nTpfW21QFwBAbzBFt6T4eEyvky2EbxFqLQKUN2s2tC6DE?cluster=devnet), [viewer A refund](https://explorer.solana.com/tx/2ztgDSA5fi4YtEQPpH43aAe1nhgWCSz3NNXQmMZeaxzX8kzASKnZ2qY6JduyXZ5RoxkDGDy2y4LfPJLJvRJrBRq2?cluster=devnet), [viewer B refund](https://explorer.solana.com/tx/4jV716sbYnkzxiKgpMjD1Pya6pazF8vCC5gseFax9qbrHwwxEtzj8RdPMVXxT1rMYLKsZYMb5aVqgqM5mWmt9Nq9?cluster=devnet). Each vault and outstanding liability was zero in the independent RPC review.
