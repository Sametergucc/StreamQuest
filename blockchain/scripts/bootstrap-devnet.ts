// Explicit Devnet-only bootstrap. Private signers stay in ignored files; output is public metadata.
import * as anchor from "@anchor-lang/core";
import { Program } from "@anchor-lang/core";
import {
  Keypair,
  PublicKey,
  SystemProgram,
  Transaction,
} from "@solana/web3.js";
import {
  createMint,
  getMint,
  getOrCreateAssociatedTokenAccount,
  mintTo,
  getAccount,
} from "@solana/spl-token";
import { readFileSync, writeFileSync, existsSync } from "fs";
import { resolve } from "path";
import { Streamquest } from "../target/types/streamquest";

async function main() {
  const base = resolve("var/private-devnet");
  const load = (name: string) => {
    const path = `${base}/${name}-keypair.json`;
    if (!existsSync(path))
      writeFileSync(path, JSON.stringify([...Keypair.generate().secretKey]), {
        mode: 0o600,
        flag: "wx",
      });
    return Keypair.fromSecretKey(
      Uint8Array.from(JSON.parse(readFileSync(path, "utf8")))
    );
  };
  // Payer/program keys must have been reviewed before deployment; never replace them here.
  for (const name of ["deployer", "program"]) {
    if (!existsSync(`${base}/${name}-keypair.json`))
      throw new Error("Prepare Devnet keys first.");
  }
  const payer = load("deployer"),
    programId = load("program").publicKey;
  const connection = new anchor.web3.Connection(
    "https://api.devnet.solana.com",
    "finalized"
  );
  if (
    (await connection.getGenesisHash()) !==
    "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
  )
    throw new Error("Not Devnet");
  if (!(await connection.getAccountInfo(programId))?.executable)
    throw new Error("Deploy the reviewed program first");
  const provider = new anchor.AnchorProvider(
    connection,
    new anchor.Wallet(payer),
    { commitment: "finalized", preflightCommitment: "confirmed" }
  );
  const idl = {
    ...JSON.parse(readFileSync("target/idl/streamquest.json", "utf8")),
    address: programId.toBase58(),
  } as Streamquest;
  const program = new Program<Streamquest>(idl, provider);
  const verifier = load("verifier"),
    coordinator = load("coordinator"),
    streamer = load("streamer"),
    viewerA = load("viewer-a"),
    viewerB = load("viewer-b");
  const mintKey = load("mint");
  const signatures: string[] = [];
  let mint = mintKey.publicKey;
  if (!(await connection.getAccountInfo(mint)))
    mint = await createMint(
      connection,
      payer,
      payer.publicKey,
      null,
      6,
      mintKey,
      { commitment: "finalized" }
    );
  const mintState = await getMint(connection, mint);
  if (
    mintState.decimals !== 6 ||
    !mintState.mintAuthority?.equals(payer.publicKey)
  )
    throw new Error("Unexpected test mint authority/decimals");
  const [config] = PublicKey.findProgramAddressSync(
    [Buffer.from("config")],
    programId
  );
  if (!(await connection.getAccountInfo(config))) {
    const [programData] = PublicKey.findProgramAddressSync(
      [programId.toBuffer()],
      new PublicKey("BPFLoaderUpgradeab1e11111111111111111111111")
    );
    signatures.push(
      await program.methods
        .initializeConfig(
          verifier.publicKey,
          coordinator.publicKey,
          payer.publicKey,
          0
        )
        .accountsPartial({
          admin: payer.publicKey,
          program: programId,
          programData,
          config,
          rewardMint: mint,
          systemProgram: SystemProgram.programId,
        })
        .rpc()
    );
  }
  const state = await program.account.platformConfig.fetch(config);
  if (
    !state.rewardMint.equals(mint) ||
    !state.authorizedVerifier.equals(verifier.publicKey) ||
    !state.coordinator.equals(coordinator.publicKey)
  )
    throw new Error("Existing config differs from this reviewed bootstrap");
  for (const [name, wallet] of Object.entries({
    streamer,
    viewerA,
    viewerB,
    verifier,
    coordinator,
  })) {
    const balance = await connection.getBalance(wallet.publicKey);
    if (balance < 50_000_000)
      signatures.push(
        await provider.sendAndConfirm(
          new Transaction().add(
            SystemProgram.transfer({
              fromPubkey: payer.publicKey,
              toPubkey: wallet.publicKey,
              lamports: 50_000_000 - balance,
            })
          ),
          []
        )
      );
    const token = await getOrCreateAssociatedTokenAccount(
      connection,
      payer,
      mint,
      wallet.publicKey
    );
    if (name.startsWith("viewer")) {
      const current = (await getAccount(connection, token.address)).amount;
      if (current < 20_000_000n)
        signatures.push(
          await mintTo(
            connection,
            payer,
            mint,
            token.address,
            payer,
            20_000_000n - current,
            [],
            { commitment: "finalized" }
          )
        );
    }
  }
  await getOrCreateAssociatedTokenAccount(
    connection,
    payer,
    mint,
    payer.publicKey
  );
  writeFileSync(
    resolve("../docs/DEVNET_BOOTSTRAP.json"),
    JSON.stringify(
      {
        cluster: "devnet",
        program_id: programId.toBase58(),
        reward_mint: mint.toBase58(),
        config: config.toBase58(),
        verifier: verifier.publicKey.toBase58(),
        coordinator: coordinator.publicKey.toBase58(),
        streamer: streamer.publicKey.toBase58(),
        viewer_a: viewerA.publicKey.toBase58(),
        viewer_b: viewerB.publicKey.toBase58(),
        signatures,
      },
      null,
      2
    )
  );
  console.log(
    "Devnet test mint/config bootstrapped; public IDs and real signatures recorded."
  );
}
main().catch((error: Error) => {
  console.error(error.message);
  process.exitCode = 1;
});
