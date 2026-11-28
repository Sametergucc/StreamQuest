# Local demo receipt rehearsal

These are actual local-validator receipts from the Phase 7 regression, not Devnet transactions or live gameplay. No timed video/pitch is claimed.

| Scenario | State | Settlement signature(s) |
| --- | --- | --- |
| single_success | paid | `2P1bbppP3xguzTgqnduBUq67eAyNvm1Swf1a6EeEsFfPvqoS5Z2mPBNHkQc7CgNZZ5FPm5GySVrcwi3eBQABx2Z5` |
| multiple_success | paid | `3iafuKme1j32SEqKLrgvDkPrZ3BPnqXy83Sb1QjsWjXzmyiuJUYWwhUhxGsAf5pkX8UzUXhfjwjiA7PXUm63Afsp` |
| failure_refunds | refunded | `4L68vSp2eNKpZuh6RBiF2dhL9BYA1UGC3fXDZtYgTfCdwpcnXKpCafuyHNE7LMj6F94uXQwcnpVwdNq4y6dPxhp4`<br>`2jMrgUZWru1XRPFF1g9ZtLmrEZnjZBjyTTMExQd9x5T24Afk7TqnvCrXqWS4riLY3niAJbUP3FBWPT7ZEffnQKFd` |
| rejection | refunded | `25i59d1UbAQie348SgyU5GzdSHxk1AVenXen26Vh83AvaReFEKRYb5zxxsnLzM1gsFr2nsCNMZgtb638UkSnHtWT` |
| manual_review | paid | `2s7BrBU6wjiJYhpjWYhYcKGHo9NLh1DGdHxozvbiw3AmoUETauMpcZsZVtfA1bTyKyoVUHUctz4N9i4VibHDHHa7` |
| expiry | refunded | `3c9A1AgGPqViahDZf84yJK1GdrcpHDrAw1Am5x2sPnneekfLtraVxscRNzyQhFja3oaQebzqTy7xyA1RFTSLQUZG` |

Genesis: `3TnL9SGXBeVx8zMnKygchjFeNn1RctYNe1pfryLatq2b`. All six vaults were empty. Successful one-contributor payout was 975,000 base units plus 25,000 fee; two-contributor payout was 1,950,000 plus 50,000 fee. Failed contributions each returned 1,000,000 base units. Inspect `PHASE7_LOCAL_RESULTS.json` for exact public addresses and balance deltas. Local services were stopped on exit; these signatures need that retained ledger to be queried.
