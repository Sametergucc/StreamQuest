# StreamQuest blockchain workspace

Anchor escrow program for test rewards. A deployment selects either a six-decimal SQUSD mint or the nine-decimal native wrapped SOL mint at initialization. The program ID in `Anchor.toml` is the **local generated ID**. Its private deployment keypair is ignored by Git. Both separate Devnet programs have verified ProgramData and distinct mint configurations. The contract remains unaudited. [SQUSD deployment](../docs/DEVNET_FUNDING.md) · [SOL deployment](../docs/DEVNET_SOL.md)

## Toolchain

- WSL2 Ubuntu, Rust toolchain `1.89.0` for host builds, Anchor CLI and crates `1.2.2`, Solana CLI/validator `4.1.2`, platform-tools `v1.57` with SBPF v3, Node.js 24.15.0 and pnpm 10.11.0 for the local test harness.
- Install through the official [Solana](https://solana.com/docs/intro/installation/dependencies) and [Anchor](https://www.anchor-lang.com/docs/installation) instructions. Confirm `anchor --version`, `solana --version`, `rustc --version`, `pnpm --version` in Ubuntu.
- Run commands from this directory in Ubuntu. Keep test keypairs outside Git and never use mainnet funds.

## Build and test

```bash
pnpm install --frozen-lockfile
anchor build
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy \
  anchor test --skip-build --validator legacy
```

Anchor 1.2 uses Surfpool by default; `--validator legacy` selects the installed `solana-test-validator`. On this machine proxy variables intercepted localhost RPC, hence the explicit `env -u` for the test command. The integration suite creates a local SQUSD mint and test token accounts, then exercises real deposit, payout, refund, expiry and negative transactions. A fresh local ledger is started by `anchor test`. No Devnet transaction is sent.
`[test] upgradeable = true` in `Anchor.toml` loads the program with the provider wallet as upgrade authority, allowing the protected one-time config initialization to run. The test wallet must remain the upgrade authority while initializing config. [Anchor's test configuration](https://v2.anchor-lang.com/docs/v1/reference/#upgradeable) documents this setting.

If `target/deploy/streamquest-keypair.json` is absent on a fresh checkout, create a **new local-only** deployment keypair and run `anchor keys sync`, then rebuild. This changes the local program ID in `Anchor.toml` and `declare_id!`; never commit the private key. `anchor test` also requires a local wallet at `~/.config/solana/id.json`, created with `solana-keygen new --silent --no-bip39-passphrase --outfile ...` if absent.

## Manual local SQUSD mint

In separate Ubuntu terminals:

```bash
bash scripts/start-local-validator.sh
```

Then, after funding the local fee payer with `solana --url http://127.0.0.1:8899 airdrop 2`, run:

```bash
bash scripts/create-local-squsd.sh
spl-token --url http://127.0.0.1:8899 create-account <MINT_ADDRESS>
bash scripts/mint-local-squsd.sh <MINT_ADDRESS> <RECIPIENT_TOKEN_ACCOUNT> 10.000000
```

These scripts hardcode localhost and cannot target Devnet or Mainnet. The SQUSD name/symbol is an application label; this Phase 1 mint has no on-chain metadata. The mint authority remains the local fee payer and must not be reused in a production configuration. Amounts in the program are integer base units; CLI decimal syntax is for local provisioning only.

## Trust and lifecycle

The program verifies deposits, fixed recipient ownership, one-time payout and per-contributor refunds. The upgrade authority initializes config. A trusted coordinator selects or refunds candidates after the funding deadline; an authorized verifier attests the gameplay result. The implemented backend constrains voting, evidence and selection through its official API path. The program does not store stream/round identity or vote tallies, so coordinator/verifier/upgrade trust remains explicit. See [the contract specification](../docs/BLOCKCHAIN.md) and [actual Devnet acceptance](../docs/DEVNET_DEMO.md).
