# Phase 7 security review — 2026-11-27

This is an implementation review for the local/Devnet hackathon MVP, not an independent audit or a production launch approval.

## Findings addressed

- **Concurrent funding projection:** independent funding intents could read finalized snapshots concurrently and overwrite a newer total with an older one. Funding reconciliation now locks the Quest row before RPC verification. The PostgreSQL concurrency test deliberately makes the earlier synthetic snapshot finish later; the total remains correct.
- **Blocking row locks in async handlers:** a synchronous PostgreSQL lock held/requested around awaited RPC could stall the HTTP event loop. Funding, action, verification, expiry and settlement reconciliation now execute as synchronous FastAPI worker-thread handlers, with the asynchronous RPC verifier run inside that worker. Financial correctness still requires finalized RPC; moving threads does not weaken validation. Real PostgreSQL concurrency tests pass.
- **Authentication context:** verification now checks the current API domain and cluster prefix as well as the stored, single-use signed nonce. Validly signed nonces created for another API domain or cluster are rejected. Request wallet/message/signature sizes are bounded.
- **Network/configuration safety:** only localnet and Devnet are allowed. Local RPC must be loopback HTTP; Devnet uses HTTPS and the API verifies the actual Devnet genesis hash at startup. Bad public keys, oversized upload limits and insecure cookies for HTTPS origins fail configuration validation. The web provider also rejects mainnet and non-loopback localnet endpoints.
- **Dependencies:** upgraded FastAPI to 0.165.0, Starlette to 1.10.0, PyNaCl to 1.6.2 and pytest to 9.2.0. Removed unused frontend packages, including the broad wallet bundle, frontend Anchor and unused Zod. Disabled automatic React Native peer installation for this browser application. Pinned patched PostCSS 8.5.23, Sharp 0.35.5 and jayson UUID 11.1.1; upgraded ESLint to 9.39.5. Exact versions are in lockfiles.

## Dependency findings after changes

| Scope | Observed result | Remaining limitations |
| --- | --- | --- |
| Python lock | pip-audit: no known vulnerabilities | Fully pinned freeze is not a hash-verified supply-chain attestation. One TestClient/httpx deprecation warning remains. |
| Rust Cargo.lock | cargo-audit 0.23.0: zero known vulnerabilities | bincode maintenance advisory RUSTSEC-2025-0141 is inherited from the SDK. No claim of independent cryptographic/contract audit. |
| Web pnpm lock | zero critical/high/low, three moderate advisories | Transitive stream-json 1.9.1 via jayson; npm audit still exits nonzero. |

The remaining npm advisories are GHSA-528h-pc64-c93x, GHSA-hqr4-qq8f-hg3x and GHSA-mjw6-4jj6-33hc. The installed Solana SDK imports `jayson/lib/client/browser` (verified in `@solana/web3.js/lib/index.browser.esm.js`), rather than the streaming Node server parser. StreamQuest exposes neither a jayson server nor a stream-json upload parser. Treat these as reviewed transitive risks for this limited demo; do not suppress them or claim an all-clear npm audit. Forcing stream-json 3.6 into a consumer that requires the v1 API would be a major unverified compatibility change. A future SDK/parent upgrade or replacement must remove the dependency before a broader production launch. [Advisory 1](https://github.com/advisories/GHSA-528h-pc64-c93x), [advisory 2](https://github.com/advisories/GHSA-hqr4-qq8f-hg3x), [advisory 3](https://github.com/advisories/GHSA-mjw6-4jj6-33hc).

Local startup exposed duplicate wallet contexts from peer-specific adapter copies. The graph now pins wallet-adapter-react 0.15.39 and Webpack aliases it to one module. Typecheck/lint and a clean browser room/modal check passed; no extension signature was approved. A fresh npm audit after this graph change again returned zero critical/high/low and three moderate findings (exit 1). Browser-irrelevant React Native peers plus bs58/web3 peer-range warnings remain explicit limitations.

The initial scans found 18 Python advisory records in three packages and 50 npm findings (one critical, 26 high, 21 moderate, two low). Counts describe scanner records, not an estimate of exploitable endpoints. The reviewed changes reduced the web graph from 1,158 to approximately 517 resolved packages. The release secret heuristic found no high-confidence private keys in versionable source; generated Devnet keys and test evidence are ignored by Git. It does not prove absence of every possible credential.

## Retained trust and deployment limits

The coordinator, verifier and upgrade authority remain trusted. OCR scores are provisional, screenshots do not prove original gameplay authenticity, and operator review is a privileged assertion. On-chain constraints still fix recipients and prevent duplicate payout/claims. Reconcile before closing chain accounts. Untracked surplus can prevent escrow closure without preventing tracked payout/refund liabilities.

Web/API hosting remains local. Internet hosting needs TLS, secure cookies, ingress rate limits/quotas, encrypted evidence storage, malware scanning, retention/deletion policy and operational monitoring before accepting untrusted public uploads. Use separate databases/session stores per domain and cluster; never repurpose a live authenticated database by changing its network setting. No mainnet assets or real USDC are permitted. Actual Devnet settlement receipts now passed independent finalized-RPC review; browser-extension signing and a timed spoken pitch remain unchecked.
