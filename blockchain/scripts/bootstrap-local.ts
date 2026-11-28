/** Persistent local development setup. Never connects to a public Solana network. */
import * as anchor from "@anchor-lang/core";
import { Program } from "@anchor-lang/core";
import { Keypair, PublicKey, SystemProgram } from "@solana/web3.js";
import {
  createMint,
  getMint,
  getOrCreateAssociatedTokenAccount,
} from "@solana/spl-token";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "fs";
import { resolve } from "path";
import { Streamquest } from "../target/types/streamquest";

async function main() {
  if (
    process.env.STREAMQUEST_SOLANA_CLUSTER !== "localnet" ||
    process.env.ANCHOR_PROVIDER_URL !== "http://127.0.0.1:8899"
  )
    throw new Error("Only the dedicated local validator is allowed");
  const base = resolve("var/private-local");
  mkdirSync(base, { recursive: true });
  const statePath = `${base}/runtime.json`;
  const previous = existsSync(statePath)
    ? JSON.parse(readFileSync(statePath, "utf8"))
    : {};
  const payer = Keypair.fromSecretKey(
    Uint8Array.from(
      JSON.parse(readFileSync(process.env.ANCHOR_WALLET!, "utf8"))
    )
  );
  const provider = new anchor.AnchorProvider(
    new anchor.web3.Connection("http://127.0.0.1:8899", "finalized"),
    new anchor.Wallet(payer),
    { commitment: "finalized", preflightCommitment: "confirmed" }
  );
  const connection = provider.connection;
  const genesis = await connection.getGenesisHash();
  if (
    [
      "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG",
      "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp",
    ].includes(genesis)
  )
    throw new Error("Refusing a public network");
  if (previous.genesis_hash && previous.genesis_hash !== genesis)
    throw new Error(
      "Local ledger changed; inspect the saved database and configuration before recovery"
    );
  const idl = JSON.parse(
    readFileSync("target/idl/streamquest.json", "utf8")
  ) as Streamquest;
  const program = new Program<Streamquest>(idl, provider);
  if (!(await connection.getAccountInfo(program.programId))?.executable)
    throw new Error("The local program is not executable");
  if ((await connection.getBalance(payer.publicKey)) < 2000000000) {
    const signature = await connection.requestAirdrop(
      payer.publicKey,
      10000000000
    );
    await connection.confirmTransaction(signature, "finalized");
  }
  const mintPath = `${base}/mint-keypair.json`;
  if (!existsSync(mintPath))
    writeFileSync(mintPath, JSON.stringify([...Keypair.generate().secretKey]), {
      flag: "wx",
      mode: 0o600,
    });
  const mintKey = Keypair.fromSecretKey(
    Uint8Array.from(JSON.parse(readFileSync(mintPath, "utf8")))
  );
  if (!(await connection.getAccountInfo(mintKey.publicKey)))
    await createMint(connection, payer, payer.publicKey, null, 6, mintKey, {
      commitment: "finalized",
    });
  const mint = await getMint(connection, mintKey.publicKey);
  if (mint.decimals !== 6 || !mint.mintAuthority?.equals(payer.publicKey))
    throw new Error("Unexpected local SQUSD mint");
  const [config] = PublicKey.findProgramAddressSync(
    [Buffer.from("config")],
    program.programId
  );
  if (!(await connection.getAccountInfo(config))) {
    const [programData] = PublicKey.findProgramAddressSync(
      [program.programId.toBuffer()],
      new PublicKey("BPFLoaderUpgradeab1e11111111111111111111111")
    );
    await program.methods
      .initializeConfig(payer.publicKey, payer.publicKey, payer.publicKey, 0)
      .accountsPartial({
        admin: payer.publicKey,
        program: program.programId,
        programData,
        config,
        rewardMint: mintKey.publicKey,
        systemProgram: SystemProgram.programId,
      })
      .rpc();
  }
  const platform = await program.account.platformConfig.fetch(config);
  if (
    !platform.rewardMint.equals(mintKey.publicKey) ||
    !platform.authorizedVerifier.equals(payer.publicKey) ||
    !platform.coordinator.equals(payer.publicKey) ||
    platform.platformFeeBps !== 0
  )
    throw new Error(
      "Existing local configuration differs; refusing to replace it"
    );
  await getOrCreateAssociatedTokenAccount(
    connection,
    payer,
    mintKey.publicKey,
    payer.publicKey
  );
  const state = {
    ...previous,
    cluster: "localnet",
    genesis_hash: genesis,
    program_id: program.programId.toBase58(),
    reward_mint: mintKey.publicKey.toBase58(),
    streamer_wallet: payer.publicKey.toBase58(),
    verifier_wallet: payer.publicKey.toBase58(),
    coordinator_wallet: payer.publicKey.toBase58(),
    platform_fee_bps: 0,
    rpc: "http://127.0.0.1:8899",
    api_url: "http://localhost:8001/api/v1",
  };
  writeFileSync(statePath, JSON.stringify(state, null, 2) + "\n");
  console.log(
    "Local validator, real SQUSD mint and platform configuration ready."
  );
}
main().catch((error: Error) => {
  console.error(error.message);
  process.exitCode = 1;
});
