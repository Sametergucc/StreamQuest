# Devnet SOL rewards

The separate SOL deployment was approved on 2026-11-28. The program and its zero-fee configuration are finalized on Devnet. The native SPL mint uses nine decimal places. The browser test runtime uses its own database and Devnet session cookie.

- [Executable SOL program](https://explorer.solana.com/address/Ah7QkzBa6qrUYWyFVLF5ssvEYdiwmRb7u7fLBgiZXXXP?cluster=devnet)
- [Finalized deployment](https://explorer.solana.com/tx/a3qAQrAg3ynWewcErPydqXoUBCRkBWzVdNXrDEkyyX4gJMwLMPSnwia48wnxfC1Uoh5hzszkiM5C2D6dLgxC65e?cluster=devnet)
- [Finalized SOL configuration](https://explorer.solana.com/address/EFKLajtiHyrBr2witiNgBuSd32MMzcwLndqPtTR6Nd7h?cluster=devnet)
- [Wrapped SOL mint](https://explorer.solana.com/address/So11111111111111111111111111111111111111112?cluster=devnet)

The 391,680 deployed program bytes match the isolated artifact SHA-256 `99f61208ac67ea17d6a3550eb824f12128365a795a013dc753595461046d5878`. An independent finalized read also matched the older SQUSD program's original byte hash. The new upload resumed only the five missing chunks whose recorded signatures expired unseen. The loader closed the consumed buffer. [Deployment receipt](DEVNET_SOL_DEPLOYMENT.json) · [Bootstrap receipts](DEVNET_SOL_BOOTSTRAP.json) · [Solana deployment documentation](https://solana.com/docs/core/programs/program-deployment)

## Local preview

From PowerShell 7 run `scripts/start-devnet-sol.ps1` to launch the separate Devnet gallery and local API on port 18078. The preview uses the public Devnet RPC. Its WSL PostgreSQL instance uses port 55449 and stores its data separately from localnet and the prior Devnet demo. The test UI wraps SOL when the wallet approves funding. Settlement credits the recipient's wrapped SOL account. [Devnet gallery](http://localhost:3001/enter) · [Recorded GTA V test room](http://localhost:3001/games/gta5/5f9fb8fa-1d9b-4c4f-b28a-6c9bae13cff6) · [Wrapped SOL documentation](https://solana.com/docs/tokens/basics/sync-native)

## Finalized payment and refund evidence

- The successful quest paid the streamer 0.002 SOL in wrapped SOL. The streamer also redeemed the payout to native SOL in a separate signed transaction. [Payout](https://explorer.solana.com/tx/2mPuyWHyFEPrCcpxMuA2weDot3Swg7TmMmLP5yVgXyYH6JPo6LN1igpQdFQ2s1paM7wmTW7pRZVEngsox1QYy9s5?cluster=devnet) · [Redemption](https://explorer.solana.com/tx/367EuumCpc3f7LhizEVF1nnrV9Zjr1cqZgRmWPfdodH9ZwP9MccgxSPh8DaYdWSHnHp9TmxojYnNKRUtJb7yWqsr?cluster=devnet)
- The failed quest refunded 0.001 SOL in wrapped SOL to each of the two original contributors. [Viewer A refund](https://explorer.solana.com/tx/3mDDQXnTh5hXWQ5atZzHB6ASWk2kuBCg77NJTtaN631Y5zQdXPo4sGQBwbhEUaz34s6Jk8PydH8W66iKNVGvs6nd?cluster=devnet) · [Viewer B refund](https://explorer.solana.com/tx/62c65qTbz16jRf6QG2E3ttgMxkoRhHV58i5urf5D7ENc6UsiVq3XfDFmBicKwFFirCJJdCjnV9Q5D4gZRMqsp7SJ?cluster=devnet)

Independent reads from finalized Devnet RPC matched all four contributions, all three settlement transfers, the redemption and the two empty vaults with zero remaining liability. Both scenarios used dedicated programmatic test signers, real voting deadlines and labeled historical screenshot replay. Browser-extension signing and a timed spoken rehearsal remain open Phase 7 checks. [Demo receipts](DEVNET_SOL_DEMO_RESULTS.json) · [Independent finalized acceptance](DEVNET_SOL_ACCEPTANCE.json)

## Operator records

Keep the new keys and the separate deployment and demo journals in the ignored `blockchain/var/private-devnet-sol/` directory. The existing test deployment payer funded this separate release. Independent verifier, coordinator, streamer and two viewer signers belong to the SOL demo. Preserve both sets of deployment and demo records. Start the preview in API mode after the funded run instead of repeating it. Inspect finalized state and saved signature expiry before replacing any uncertain transaction.
