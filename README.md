# StreamQuest

<img src="apps/web/public/brand/streamquest-logo.png" alt="StreamQuest wordmark" width="390">

**Don't just watch. Choose the challenge.**

StreamQuest turns a livestream into a shared gameplay challenge. Viewers suggest what the creator should attempt, vote on the next challenge, and can fund a GTA V race reward with test tokens on Solana. The streamer decides whether to accept. A verified win pays the streamer, and eligible failed or expired quests let contributors claim their original amounts.

[Open the web demo](https://streamquest-discovery-bdpyud27m-sameterguccs-projects.vercel.app) · [How a quest works](#how-a-quest-works) · [Devnet receipts](#devnet-receipts) · [Run locally](#run-locally)

## The problem

| What happens during a stream | What StreamQuest adds |
| --- | --- |
| Challenge ideas get buried in chat. | An in-player challenge list keeps rules and voting visible while the stream plays. |
| The audience has several suggestions and one creator can attempt only one at a time. | A timed vote gives each signed-in wallet one changeable ballot. The streamer can accept or decline the community's choice. |
| A donation can leave the creator and viewer with different expectations. | The Solana program holds test rewards in escrow and enforces the payout or individual refund rules. |

## How a quest works

1. **Suggest and fund.** A viewer opens a GTA V broadcast and proposes a `RACE_WIN` challenge. Viewers can approve wallet transactions to contribute to its reward vault.
2. **Vote.** When funding closes, eligible challenges enter a timed vote. The backend records each wallet's ballot and computes the winner. The authorized coordinator signs the on-chain selection.
3. **Accept and play.** The streamer accepts the challenge in their wallet, attempts it on stream, and submits result evidence.
4. **Verify and settle.** The worker extracts supported leaderboard observations and sends ambiguous or additional-rule cases to manual review. The authorized verifier signs the result. The program then permits the streamer payout or individual contributor refunds.

```mermaid
flowchart LR
    A["Viewers fund a race quest"] --> B["Community votes"]
    B --> C["Coordinator selects winner"]
    C --> D{"Streamer accepts?"}
    D -->|Yes| E["Evidence and authorized verification"]
    D -->|Declines| G["Contributors claim refunds"]
    E -->|Verified win| F["Streamer receives reward"]
    E -->|Verified failure or expiry| G
```

## What you can try

| Surface | Experience | Where |
| --- | --- | --- |
| Welcome and game gallery | Choose from six games, including GTA VI, GTA V, Counter-Strike 2, Apex Legends, Cyberpunk 2077, and Forza Horizon 5. Open Twitch channels or share a watch room from a Twitch or YouTube link. | [Hosted web demo](https://streamquest-discovery-bdpyud27m-sameterguccs-projects.vercel.app/enter) |
| Broadcast rooms | Creators publish a Twitch or YouTube link. Viewers can move and resize the translucent challenge panel over the video, including in fullscreen. | Local stack |
| Community challenges | Viewers propose rules and vote. The creator can accept or decline the winning proposal. | Local stack |
| Funded GTA V races | Contribute test rewards, vote, submit race results, and reconcile the payout or refunds against finalized chain state. | Local stack and [recorded Devnet runs](docs/DEVNET_SOL.md) |

## Architecture

| Layer | Stack | Responsibility |
| --- | --- | --- |
| Web | Next.js, TypeScript, Solana Wallet Standard | Game discovery, video playback, challenge controls, and wallet approval |
| API and database | FastAPI, PostgreSQL, WebSockets | Signed wallet sessions, room metadata, ballots, and finalized transaction reconciliation |
| Evidence worker | Tesseract, FFmpeg | Extract leaderboard observations from supported evidence and queue ambiguous cases for review |
| Escrow | Rust, Anchor, Solana | Hold deposits, validate signer roles and deadlines, and enforce payouts and refunds |

The backend owns ballots and metadata. On-chain accounts and finalized transfers determine balances and settlement. Gameplay verification depends on the authorized verifier, and on-chain selection depends on the coordinator. The contract is unaudited. StreamQuest uses localnet or Devnet test assets. [Architecture](docs/ARCHITECTURE.md) · [Contract and authorities](docs/BLOCKCHAIN.md) · [Security review](docs/PHASE7_SECURITY_REVIEW.md)

## Devnet receipts

The SOL demo used historical race screenshots as labeled evidence and separate programmatic test wallets. Independent finalized RPC checks confirmed the settlement transfers and zero remaining escrow liability in both cases. The program uses wrapped SOL for escrow. The success demo also verified redemption to native SOL.

| Verified action | Observed result |
| --- | --- |
| [Devnet program deployment](https://explorer.solana.com/address/Ah7QkzBa6qrUYWyFVLF5ssvEYdiwmRb7u7fLBgiZXXXP?cluster=devnet) | Deployed program bytes matched the built artifact. |
| [Successful race payout](https://explorer.solana.com/tx/2mPuyWHyFEPrCcpxMuA2weDot3Swg7TmMmLP5yVgXyYH6JPo6LN1igpQdFQ2s1paM7wmTW7pRZVEngsox1QYy9s5?cluster=devnet) | The streamer received **0.002 SOL** in wrapped SOL. |
| Failed race refunds | Each original contributor received **0.001 SOL** in wrapped SOL. [Viewer A](https://explorer.solana.com/tx/3mDDQXnTh5hXWQ5atZzHB6ASWk2kuBCg77NJTtaN631Y5zQdXPo4sGQBwbhEUaz34s6Jk8PydH8W66iKNVGvs6nd?cluster=devnet) · [Viewer B](https://explorer.solana.com/tx/62c65qTbz16jRf6QG2E3ttgMxkoRhHV58i5urf5D7ENc6UsiVq3XfDFmBicKwFFirCJJdCjnV9Q5D4gZRMqsp7SJ?cluster=devnet) |
| [Native SOL redemption](https://explorer.solana.com/tx/367EuumCpc3f7LhizEVF1nnrV9Zjr1cqZgRmWPfdodH9ZwP9MccgxSPh8DaYdWSHnHp9TmxojYnNKRUtJb7yWqsr?cluster=devnet) | The streamer redeemed the wrapped payout. |

[SOL acceptance report](docs/DEVNET_SOL_ACCEPTANCE.json) · [SOL demo notes](docs/DEVNET_SOL.md) · [Earlier SQUSD Devnet demo](docs/DEVNET_DEMO.md)

## Run locally

### Browse the frontend

With Node.js and pnpm installed, run from the repository root in PowerShell:

```powershell
cd apps/web
pnpm install --frozen-lockfile
$env:NEXT_PUBLIC_DISCOVERY_ONLY = "true"
$env:NEXT_PUBLIC_SOLANA_NETWORK = "devnet"
pnpm dev
```

Open [localhost:3000](http://localhost:3000). Discovery mode includes the game gallery, Twitch channels and link-shared watch rooms. It can run without the API.

### Use the full local stack

The full stack uses a Solana test validator, PostgreSQL, the API, and the evidence worker. On a fresh checkout, prepare the local program and wallet, configure the API environment and database, then connect the web app. [Blockchain setup](blockchain/README.md) · [API setup](apps/api/README.md) · [Web setup](apps/web/README.md)

On the prepared Windows and WSL2 development machine, use the launcher in a fresh PowerShell 7 session from the repository root:

```powershell
.\scripts\start-local.ps1
```

The launcher uses [localhost:3000](http://localhost:3000) for the web app and [localhost:8001/ready](http://localhost:8001/ready) for the API readiness check. Its media tool paths reflect the development machine. [Local runtime details](docs/LOCAL_APP.md)

## Repository map

| Path | What's inside |
| --- | --- |
| [`apps/web/`](apps/web/) | Next.js frontend, Twitch and YouTube embeds, and wallet actions |
| [`apps/api/`](apps/api/) | FastAPI application, migrations, evidence worker, and tests |
| [`blockchain/`](blockchain/) | Anchor escrow program, validator tests, and Devnet tooling |
| [`docs/`](docs/) | Architecture, deployment notes, test reports, and receipts |

Phase 7 remains open for a timed spoken rehearsal and browser-extension signing acceptance. [Handoff and verification status](HANDOFF.md) · [Task checklist](TASKS.md)
