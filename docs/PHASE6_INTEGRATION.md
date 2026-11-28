# Phase 6 local integration

## Implemented flow

The API prepares `settle_success` and `claim_refund` instructions and reconciles actual finalized transactions at `/api/v1/quests/{id}/settlement/{prepare,reconcile}`. Both take an `action` of `payout` or `refund`; reconciliation also takes a signature. Preparation never signs or moves funds. Payout is permissionless, with fixed streamer/configured fee recipients. Refund requires the connected contributor's on-chain Contribution PDA and original amount. Amounts and fees use integer base units.

Reconciliation checks the program, exact instruction discriminator and ordered accounts, contributor signer for refunds, finalized Quest/Contribution state, and the exact multiset of inner SPL `transferChecked` destinations and amounts. Mint, six decimals, vault and Quest authority must match. The Quest row is locked, ChainAction signatures are unique, and retries of the same matching receipt are idempotent. A missing finalized transaction remains pending; no transfer is resubmitted. Only then are financial projections, audit records and versioned room events updated.

The frontend creates canonical recipient token accounts idempotently when needed, signs the prepared transaction and reconciles the returned signature. Once a signature is known, retries in that mounted control only check that signature. The UI does not call itself a source of financial truth. A browser wallet extension walkthrough remains unperformed.

## Reproduction

```powershell
wsl.exe -d Ubuntu -- bash /mnt/c/Users/ERGUC/Documents/ChatGPT/StreamQuest/apps/api/scripts/phase6_integration.sh
```

Run with allowed WSL access outside the execution sandbox. The harness creates fresh PostgreSQL 18 `streamquest_test` on loopback port 55446 and a new disposable validator ledger, RPC 18899, faucet 19900 and ports 19000–19100. It deploys the existing local `streamquest.so` at genesis as upgradeable with the local test wallet authority. It does not reset or reuse a developer ledger or database. The script stops both services on exit. The TypeScript driver starts/stops the API on 18066 and a real OCR worker; test secrets stay in memory. Only operator role provisioning writes directly to the database; no funded/voting/verification/settlement state is seeded or backdated.

The driver uses wallet-signature login and actual metadata/create/fund/reconcile requests, the production 60-second voting deadline, signed coordinator selection and streamer decisions, real private evidence and OCR, and finalized verifier/expiry/settlement actions. Six scenarios are required:

1. Single-contributor first-place success and payout.
2. Two-contributor success and payout.
3. Second-place failure and each contributor's individual refund.
4. Streamer rejection and refund.
5. Inconclusive evidence, actual verification deadline expiry and permissionless recovery/refund.
6. Inconclusive evidence, explicitly labeled development operator review, authorized verifier signature and payout.

The second success uses a PNG re-encoding of the same attributed Cfx.re screenshot. It is derived evidence, not independent footage. The manual-review success is an intentional operator decision to exercise the trust path; the low-resolution screenshot is insufficient on its own. Capture timestamps are test claims, not proof of live gameplay. No chain RPC is mocked in these six scenarios. This is a source/API integration harness, not a browser extension click-through.

The test config uses 250 basis points to exercise nonzero fee arithmetic. Assertions compare real streamer/fee/contributor balances and empty vaults, terminal on-chain status and REST projections, signature idempotency and refusal of repeat refund preparation. The raw report `PHASE6_RESULTS.json` contains real signatures, public addresses and observed balances. A run with fewer than six passing result records is incomplete and must not be cited as acceptance.

## Checks and limits

Synthetic-RPC unit tests in `apps/api/tests/test_settlement.py` exercise wrong recipient, amount, mint, source, authority, decimals, signer, discriminator, account order, failed transaction, duplicate transfer and pending finality. They are separate from actual-validator acceptance. The unchanged Anchor suite's broader adversarial coverage remains historical Phase 1/5 evidence. No new contract build is needed for the API integration layer.

The optional OBS overlay is deferred. Phase 7 still owns release regression/security review, Devnet deployment and the demonstration. Existing coordinator/verifier/upgrade-authority trust, provisional OCR score, unencrypted development evidence storage and gameplay authenticity limitations remain.

Reconcile before closing on-chain Quest/Contribution accounts. Current receipt verification reads their finalized state; reconstruction after account closure is not implemented. Canonical ATAs are the supported API destination path, while the contract itself permits other correctly owned token accounts.

## Acceptance result — 2026-11-27

All six scenarios passed in one composite Mocha test on the fresh run `/tmp/streamquest-phase6-RZkakJ`. Genesis hash: `4XxXHYtu4UM1eMipQAkCYPq3JKaqwGS9L5X5e46VLnCj`. The current API regression passed 62 tests with zero skips and 545 warnings; migration round trip, Ruff, TypeScript, frontend typecheck/lint/build and shell syntax passed. Exact commands and corrected initial failures are in `HANDOFF.md`; signatures and observed balances are in `PHASE6_RESULTS.json`. No Devnet/mainnet use. Phase 6 is complete; stop and await approval for Phase 7.
