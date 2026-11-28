import * as anchor from "@anchor-lang/core";
import { BN, Program } from "@anchor-lang/core";
import { expect } from "chai";
import { existsSync, readFileSync, writeFileSync } from "fs";
import {
  ASSOCIATED_TOKEN_PROGRAM_ID,
  TOKEN_PROGRAM_ID,
  createMint,
  getAccount,
  getAssociatedTokenAddressSync,
  getOrCreateAssociatedTokenAccount,
  mintTo,
} from "@solana/spl-token";
import {
  Keypair,
  PublicKey,
  SYSVAR_CLOCK_PUBKEY,
  SystemProgram,
} from "@solana/web3.js";
import { Streamquest } from "../target/types/streamquest";

describe("streamquest local-validator escrow", () => {
  const provider = anchor.AnchorProvider.env();
  anchor.setProvider(provider);
  const program = anchor.workspace.streamquest as Program<Streamquest>;
  const payer = Keypair.fromSecretKey(
    Uint8Array.from(
      JSON.parse(readFileSync(process.env.ANCHOR_WALLET!, "utf8"))
    )
  );
  const viewerA = Keypair.generate();
  const viewerB = Keypair.generate();
  const streamer = Keypair.generate();
  const verifier = Keypair.generate();
  const coordinator = Keypair.generate();
  const feeRecipient = Keypair.generate();
  const outsider = Keypair.generate();
  const [config] = PublicKey.findProgramAddressSync(
    [Buffer.from("config")],
    program.programId
  );
  const [programData] = PublicKey.findProgramAddressSync(
    [program.programId.toBuffer()],
    new PublicKey("BPFLoaderUpgradeab1e11111111111111111111111")
  );

  let rewardMint: PublicKey;
  let wrongMint: PublicKey;
  let viewerAToken: PublicKey;
  let viewerBToken: PublicKey;
  let streamerToken: PublicKey;
  let feeToken: PublicKey;
  let wrongToken: PublicKey;

  const rulesHash = Array(32).fill(7);
  const evidenceHash = Array(32).fill(9);
  const chainNow = async () => {
    const account = await provider.connection.getAccountInfo(
      SYSVAR_CLOCK_PUBKEY
    );
    if (!account) throw new Error("Solana Clock sysvar is unavailable");
    return Number(account.data.readBigInt64LE(32));
  };
  const bn = (value: number) => new BN(value);
  const sleepUntil = async (unixTime: number) => {
    while ((await chainNow()) < unixTime) {
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  };
  const expectReject = async (action: () => Promise<unknown>) => {
    let rejected = false;
    try {
      await action();
    } catch {
      rejected = true;
    }
    expect(rejected, "transaction must be rejected").to.equal(true);
  };
  const record = async (label: string, signature: string) => {
    const status = await provider.connection.getSignatureStatus(signature, {
      searchTransactionHistory: true,
    });
    expect(
      status.value,
      `${label} signature must be on the local ledger`
    ).to.not.equal(null);
    expect(status.value?.err, `${label} transaction must succeed`).to.equal(
      null
    );
    console.log(`${label}: ${signature}`);
  };
  const writePhase5ApiCase = (
    name: string,
    values: {
      quest_id: number;
      quest: string;
      creator_wallet: string;
      streamer_wallet: string;
      verifier_wallet: string;
      reward_mint: string;
      rules_hash: string;
      evidence_hash: string;
      total_base_units: number;
      signature: string;
      accepted_at: number;
      completion_deadline: number;
      verification_deadline: number;
      decision: "SUCCESS" | "TIMEOUT";
    }
  ) => {
    const manifestPath = process.env.STREAMQUEST_PHASE5_API_MANIFEST;
    if (!manifestPath) return;
    type Manifest = {
      program_id: string;
      reward_mint: string;
      cases: Record<string, typeof values>;
    };
    const manifest: Manifest = existsSync(manifestPath)
      ? JSON.parse(readFileSync(manifestPath, "utf8"))
      : {
          program_id: program.programId.toBase58(),
          reward_mint: rewardMint.toBase58(),
          cases: {},
        };
    manifest.cases[name] = values;
    writeFileSync(manifestPath, JSON.stringify(manifest, null, 2), {
      mode: 0o600,
    });
  };
  const questPda = (id: number) =>
    PublicKey.findProgramAddressSync(
      [
        Buffer.from("quest"),
        payer.publicKey.toBuffer(),
        bn(id).toArrayLike(Buffer, "le", 8),
      ],
      program.programId
    )[0];
  const contributionPda = (quest: PublicKey, viewer: PublicKey) =>
    PublicKey.findProgramAddressSync(
      [Buffer.from("contribution"), quest.toBuffer(), viewer.toBuffer()],
      program.programId
    )[0];
  const vaultPda = (quest: PublicKey) =>
    getAssociatedTokenAddressSync(rewardMint, quest, true);

  async function createQuest(id: number, fundingSeconds = 7) {
    const quest = questPda(id);
    const vault = vaultPda(quest);
    const fundingDeadline = (await chainNow()) + fundingSeconds;
    const signature = await program.methods
      .createQuest(
        bn(id),
        streamer.publicKey,
        rulesHash,
        bn(fundingDeadline),
        bn(fundingDeadline + 12),
        bn(fundingDeadline + 24),
        bn(fundingDeadline + 36),
        bn(fundingDeadline + 48)
      )
      .accountsPartial({
        creator: payer.publicKey,
        config,
        rewardMint,
        quest,
        vault,
        tokenProgram: TOKEN_PROGRAM_ID,
        associatedTokenProgram: ASSOCIATED_TOKEN_PROGRAM_ID,
        systemProgram: SystemProgram.programId,
      })
      .rpc();
    await record(`create quest ${id}`, signature);
    return { quest, vault, fundingDeadline };
  }

  async function fund(
    quest: PublicKey,
    vault: PublicKey,
    viewer: Keypair,
    viewerToken: PublicKey,
    amount: number
  ) {
    const signature = await program.methods
      .fundQuest(bn(amount))
      .accountsPartial({
        contributor: viewer.publicKey,
        config,
        rewardMint,
        quest,
        contribution: contributionPda(quest, viewer.publicKey),
        contributorToken: viewerToken,
        vault,
        tokenProgram: TOKEN_PROGRAM_ID,
        systemProgram: SystemProgram.programId,
      })
      .signers([viewer])
      .rpc();
    await record(`fund ${amount}`, signature);
  }

  async function closeFundedQuest(quest: PublicKey, vault: PublicKey) {
    for (const viewer of [viewerA, viewerB]) {
      await program.methods
        .closeContribution()
        .accountsPartial({
          quest,
          contribution: contributionPda(quest, viewer.publicKey),
          contributor: viewer.publicKey,
        })
        .signers([viewer])
        .rpc();
    }
    expect(
      (await program.account.quest.fetch(quest)).openContributions
    ).to.equal(0);
    await program.methods
      .closeQuest()
      .accountsPartial({
        quest,
        creator: payer.publicKey,
        rewardMint,
        vault,
        tokenProgram: TOKEN_PROGRAM_ID,
      })
      .rpc();
    expect(await provider.connection.getAccountInfo(quest)).to.equal(null);
    expect(await provider.connection.getAccountInfo(vault)).to.equal(null);
  }

  async function claimAndCloseSingle(quest: PublicKey, vault: PublicKey) {
    const signature = await program.methods
      .claimRefund()
      .accountsPartial({
        contributor: viewerA.publicKey,
        rewardMint,
        quest,
        contribution: contributionPda(quest, viewerA.publicKey),
        contributorToken: viewerAToken,
        vault,
        tokenProgram: TOKEN_PROGRAM_ID,
      })
      .signers([viewerA])
      .rpc();
    await record("single contributor refund", signature);
    expect((await getAccount(provider.connection, vault)).amount).to.equal(0n);
    await program.methods
      .closeContribution()
      .accountsPartial({
        quest,
        contribution: contributionPda(quest, viewerA.publicKey),
        contributor: viewerA.publicKey,
      })
      .signers([viewerA])
      .rpc();
    await program.methods
      .closeQuest()
      .accountsPartial({
        quest,
        creator: payer.publicKey,
        rewardMint,
        vault,
        tokenProgram: TOKEN_PROGRAM_ID,
      })
      .rpc();
    expect(await provider.connection.getAccountInfo(quest)).to.equal(null);
  }

  before(async () => {
    for (const signer of [
      viewerA,
      viewerB,
      streamer,
      verifier,
      coordinator,
      outsider,
    ]) {
      const signature = await provider.connection.requestAirdrop(
        signer.publicKey,
        2_000_000_000
      );
      await provider.connection.confirmTransaction(signature, "finalized");
    }
    rewardMint = await createMint(
      provider.connection,
      payer,
      payer.publicKey,
      null,
      6
    );
    wrongMint = await createMint(
      provider.connection,
      payer,
      payer.publicKey,
      null,
      6
    );
    viewerAToken = (
      await getOrCreateAssociatedTokenAccount(
        provider.connection,
        payer,
        rewardMint,
        viewerA.publicKey
      )
    ).address;
    viewerBToken = (
      await getOrCreateAssociatedTokenAccount(
        provider.connection,
        payer,
        rewardMint,
        viewerB.publicKey
      )
    ).address;
    streamerToken = (
      await getOrCreateAssociatedTokenAccount(
        provider.connection,
        payer,
        rewardMint,
        streamer.publicKey
      )
    ).address;
    feeToken = (
      await getOrCreateAssociatedTokenAccount(
        provider.connection,
        payer,
        rewardMint,
        feeRecipient.publicKey
      )
    ).address;
    wrongToken = (
      await getOrCreateAssociatedTokenAccount(
        provider.connection,
        payer,
        wrongMint,
        viewerA.publicKey
      )
    ).address;
    await mintTo(
      provider.connection,
      payer,
      rewardMint,
      viewerAToken,
      payer,
      20_000_000
    );
    await mintTo(
      provider.connection,
      payer,
      rewardMint,
      viewerBToken,
      payer,
      20_000_000
    );
    await mintTo(
      provider.connection,
      payer,
      wrongMint,
      wrongToken,
      payer,
      1_000_000
    );
    await expectReject(() =>
      program.methods
        .initializeConfig(
          verifier.publicKey,
          coordinator.publicKey,
          feeRecipient.publicKey,
          0
        )
        .accountsPartial({
          admin: outsider.publicKey,
          program: program.programId,
          programData,
          config,
          rewardMint,
          systemProgram: SystemProgram.programId,
        })
        .signers([outsider])
        .rpc()
    );
    const signature = await program.methods
      .initializeConfig(
        verifier.publicKey,
        coordinator.publicKey,
        feeRecipient.publicKey,
        0
      )
      .accountsPartial({
        admin: payer.publicKey,
        program: program.programId,
        programData,
        config,
        rewardMint,
        systemProgram: SystemProgram.programId,
      })
      .rpc();
    await record("initialize config", signature);
  });

  it("escrows repeated and multiple contributions, rejects unauthorized actions, and pays once", async () => {
    const { quest, vault, fundingDeadline } = await createQuest(1);
    await fund(quest, vault, viewerA, viewerAToken, 5_000_000);
    await fund(quest, vault, viewerB, viewerBToken, 2_000_000);
    await fund(quest, vault, viewerA, viewerAToken, 1_000_000);
    expect((await getAccount(provider.connection, vault)).amount).to.equal(
      8_000_000n
    );
    expect(
      (
        await program.account.contribution.fetch(
          contributionPda(quest, viewerA.publicKey)
        )
      ).amount.toNumber()
    ).to.equal(6_000_000);

    await expectReject(() =>
      program.methods
        .fundQuest(bn(1_000_000))
        .accountsPartial({
          contributor: viewerA.publicKey,
          config,
          rewardMint: wrongMint,
          quest,
          contribution: contributionPda(quest, viewerA.publicKey),
          contributorToken: wrongToken,
          vault,
          tokenProgram: TOKEN_PROGRAM_ID,
          systemProgram: SystemProgram.programId,
        })
        .signers([viewerA])
        .rpc()
    );
    await sleepUntil(fundingDeadline);
    await expectReject(() =>
      program.methods
        .selectQuest()
        .accountsPartial({ config, coordinator: outsider.publicKey, quest })
        .signers([outsider])
        .rpc()
    );
    await record(
      "select winning quest",
      await program.methods
        .selectQuest()
        .accountsPartial({ config, coordinator: coordinator.publicKey, quest })
        .signers([coordinator])
        .rpc()
    );
    await expectReject(() =>
      program.methods
        .acceptQuest()
        .accountsPartial({ streamer: outsider.publicKey, quest })
        .signers([outsider])
        .rpc()
    );
    await record(
      "streamer acceptance",
      await program.methods
        .acceptQuest()
        .accountsPartial({ streamer: streamer.publicKey, quest })
        .signers([streamer])
        .rpc()
    );
    const acceptedAt = await chainNow();
    await expectReject(() =>
      fund(quest, vault, viewerA, viewerAToken, 1_000_000)
    );
    await expectReject(() =>
      program.methods
        .submitVerification(evidenceHash, true)
        .accountsPartial({
          config,
          authorizedVerifier: outsider.publicKey,
          quest,
        })
        .signers([outsider])
        .rpc()
    );
    const verificationSignature = await program.methods
      .submitVerification(evidenceHash, true)
      .accountsPartial({
        config,
        authorizedVerifier: verifier.publicKey,
        quest,
      })
      .signers([verifier])
      .rpc();
    await record("successful verification", verificationSignature);
    writePhase5ApiCase("success", {
      quest_id: 1,
      quest: quest.toBase58(),
      creator_wallet: payer.publicKey.toBase58(),
      streamer_wallet: streamer.publicKey.toBase58(),
      verifier_wallet: verifier.publicKey.toBase58(),
      reward_mint: rewardMint.toBase58(),
      rules_hash: Buffer.from(rulesHash).toString("hex"),
      evidence_hash: Buffer.from(evidenceHash).toString("hex"),
      total_base_units: 8_000_000,
      signature: verificationSignature,
      accepted_at: acceptedAt,
      completion_deadline: fundingDeadline + 36,
      verification_deadline: fundingDeadline + 48,
      decision: "SUCCESS",
    });
    const settlement = () =>
      program.methods
        .settleSuccess()
        .accountsPartial({
          config,
          rewardMint,
          quest,
          vault,
          streamerToken,
          feeToken,
          tokenProgram: TOKEN_PROGRAM_ID,
        })
        .rpc();
    if (!process.env.STREAMQUEST_PHASE5_API_MANIFEST) {
      await record("successful payout", await settlement());
      expect(
        (await getAccount(provider.connection, streamerToken)).amount
      ).to.equal(8_000_000n);
      expect((await getAccount(provider.connection, vault)).amount).to.equal(
        0n
      );
      expect((await program.account.quest.fetch(quest)).status).to.equal(6);
      await expectReject(settlement);
      await closeFundedQuest(quest, vault);
    } else {
      expect((await program.account.quest.fetch(quest)).status).to.equal(4);
    }
  });

  it("makes failure refunds individually claimable, even while paused", async () => {
    const { quest, vault, fundingDeadline } = await createQuest(2);
    await fund(quest, vault, viewerA, viewerAToken, 4_000_000);
    await fund(quest, vault, viewerB, viewerBToken, 3_000_000);
    await sleepUntil(fundingDeadline);
    await program.methods
      .selectQuest()
      .accountsPartial({ config, coordinator: coordinator.publicKey, quest })
      .signers([coordinator])
      .rpc();
    await program.methods
      .acceptQuest()
      .accountsPartial({ streamer: streamer.publicKey, quest })
      .signers([streamer])
      .rpc();
    await program.methods
      .submitVerification(evidenceHash, false)
      .accountsPartial({
        config,
        authorizedVerifier: verifier.publicKey,
        quest,
      })
      .signers([verifier])
      .rpc();
    await program.methods
      .setPause(true)
      .accountsPartial({ config, admin: payer.publicKey })
      .rpc();
    const claim = (viewer: Keypair, token: PublicKey) =>
      program.methods
        .claimRefund()
        .accountsPartial({
          contributor: viewer.publicKey,
          rewardMint,
          quest,
          contribution: contributionPda(quest, viewer.publicKey),
          contributorToken: token,
          vault,
          tokenProgram: TOKEN_PROGRAM_ID,
        })
        .signers([viewer])
        .rpc();
    await record("viewer A refund", await claim(viewerA, viewerAToken));
    expect((await getAccount(provider.connection, vault)).amount).to.equal(
      3_000_000n
    );
    await expectReject(() => claim(viewerA, viewerAToken));
    await record("viewer B refund", await claim(viewerB, viewerBToken));
    expect((await getAccount(provider.connection, vault)).amount).to.equal(0n);
    expect((await program.account.quest.fetch(quest)).status).to.equal(7);
    await closeFundedQuest(quest, vault);
    await program.methods
      .setPause(false)
      .accountsPartial({ config, admin: payer.publicKey })
      .rpc();
  });

  it("allows permissionless expiry and closes an empty quest", async () => {
    const { quest, vault, fundingDeadline } = await createQuest(3, 2);
    await sleepUntil(fundingDeadline + 12);
    await record(
      "permissionless expiry",
      await program.methods.expireQuest().accountsPartial({ quest }).rpc()
    );
    await record(
      "empty quest closure",
      await program.methods
        .closeQuest()
        .accountsPartial({
          quest,
          creator: payer.publicKey,
          rewardMint,
          vault,
          tokenProgram: TOKEN_PROGRAM_ID,
        })
        .rpc()
    );
    expect(await provider.connection.getAccountInfo(quest)).to.equal(null);
  });

  it("allows creator cancellation and refund before funding closes", async () => {
    const { quest, vault } = await createQuest(4, 20);
    await fund(quest, vault, viewerA, viewerAToken, 1_000_000);
    await record(
      "creator cancellation",
      await program.methods
        .cancelQuest()
        .accountsPartial({ creator: payer.publicKey, quest })
        .rpc()
    );
    await claimAndCloseSingle(quest, vault);
  });

  it("refunds after streamer rejection", async () => {
    const { quest, vault, fundingDeadline } = await createQuest(5);
    await fund(quest, vault, viewerA, viewerAToken, 1_000_000);
    await sleepUntil(fundingDeadline);
    await program.methods
      .selectQuest()
      .accountsPartial({ config, coordinator: coordinator.publicKey, quest })
      .signers([coordinator])
      .rpc();
    await record(
      "streamer rejection",
      await program.methods
        .rejectQuest()
        .accountsPartial({ streamer: streamer.publicKey, quest })
        .signers([streamer])
        .rpc()
    );
    await claimAndCloseSingle(quest, vault);
  });

  it("refunds nonwinning funded quest through coordinator", async () => {
    const { quest, vault, fundingDeadline } = await createQuest(6);
    await fund(quest, vault, viewerA, viewerAToken, 1_000_000);
    await sleepUntil(fundingDeadline);
    await expectReject(() =>
      program.methods
        .markRefundable()
        .accountsPartial({ config, coordinator: outsider.publicKey, quest })
        .signers([outsider])
        .rpc()
    );
    await record(
      "coordinator refundable transition",
      await program.methods
        .markRefundable()
        .accountsPartial({ config, coordinator: coordinator.publicKey, quest })
        .signers([coordinator])
        .rpc()
    );
    await claimAndCloseSingle(quest, vault);
  });

  it("expires an unselected funded quest without coordinator", async () => {
    const { quest, vault, fundingDeadline } = await createQuest(7, 2);
    await fund(quest, vault, viewerA, viewerAToken, 1_000_000);
    await sleepUntil(fundingDeadline + 12);
    await record(
      "funded quest expiry",
      await program.methods.expireQuest().accountsPartial({ quest }).rpc()
    );
    await claimAndCloseSingle(quest, vault);
  });

  it("expires an accepted quest after its verification deadline", async () => {
    const { quest, vault, fundingDeadline } = await createQuest(8, 2);
    await fund(quest, vault, viewerA, viewerAToken, 1_000_000);
    await sleepUntil(fundingDeadline);
    await program.methods
      .selectQuest()
      .accountsPartial({ config, coordinator: coordinator.publicKey, quest })
      .signers([coordinator])
      .rpc();
    await program.methods
      .acceptQuest()
      .accountsPartial({ streamer: streamer.publicKey, quest })
      .signers([streamer])
      .rpc();
    await sleepUntil(fundingDeadline + 48);
    const expirySignature = await program.methods
      .expireQuest()
      .accountsPartial({ quest })
      .rpc();
    await record("accepted quest verification timeout", expirySignature);
    expect((await program.account.quest.fetch(quest)).status).to.equal(5);
    writePhase5ApiCase("timeout", {
      quest_id: 8,
      quest: quest.toBase58(),
      creator_wallet: payer.publicKey.toBase58(),
      streamer_wallet: streamer.publicKey.toBase58(),
      verifier_wallet: verifier.publicKey.toBase58(),
      reward_mint: rewardMint.toBase58(),
      rules_hash: Buffer.from(rulesHash).toString("hex"),
      evidence_hash: Buffer.from(Array(32).fill(0)).toString("hex"),
      total_base_units: 1_000_000,
      signature: expirySignature,
      accepted_at: fundingDeadline + 24,
      completion_deadline: fundingDeadline + 36,
      verification_deadline: fundingDeadline + 48,
      decision: "TIMEOUT",
    });
    if (!process.env.STREAMQUEST_PHASE5_API_MANIFEST) {
      await claimAndCloseSingle(quest, vault);
    }
  });
});
