# StreamQuest web app — Phase 3

Next.js welcome page, game gallery, and wallet-signed broadcast rooms. The public `/` page introduces StreamQuest. The gallery at `/enter` leads to game directories and published broadcasts. The former `/room` address redirects to the gallery.

## Setup

Install from this directory with the checked-in lockfile:

```powershell
pnpm install --frozen-lockfile
pnpm dev
```

Create `apps/web/.env.local` with values for the local services. Keep API secrets in the API's environment only.

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_SOLANA_NETWORK=localnet
NEXT_PUBLIC_SOLANA_RPC_URL=http://127.0.0.1:8899
```

Set `STREAMQUEST_WEB_ORIGIN=http://localhost:3000` in the API environment. The selected stream must already exist in the API. The connected wallet needs an associated SQUSD token account with enough valueless local test tokens and SOL for account rent and fees. The chain must be initialized with the configured program and six-decimal reward mint.

## Create and fund a quest

The create dialog uses the Phase 2 stream and blockchain config endpoints, authenticates by a signed wallet challenge, registers quest metadata, sends the Anchor `create_quest` instruction, requests a funding intent, then sends `fund_quest`. It waits for finalized chain confirmation before posting the real funding signature to the API reconciler. The UI displays returned signatures and Explorer links and does not auto-resubmit an uncertain transaction.

Funded challenge creation uses the `RACE_WIN` template in a published GTA V broadcast. The local wallet flow needs a browser-injected Wallet Standard wallet with message signing enabled.

## Quality checks

```powershell
pnpm typecheck
pnpm lint
pnpm build
```

Frontend checks do not replace local-validator/API integration with a test wallet. The user must review wallet details and approve each transaction in their wallet; no transaction is sent automatically on page load.
