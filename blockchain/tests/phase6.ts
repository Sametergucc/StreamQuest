import * as anchor from "@anchor-lang/core";
import { BN, Program } from "@anchor-lang/core";
import { expect } from "chai";
import { createHash, createPrivateKey, sign } from "crypto";
import { readFileSync, writeFileSync } from "fs";
import { spawn, spawnSync, ChildProcess } from "child_process";
import { resolve } from "path";
import {
  ASSOCIATED_TOKEN_PROGRAM_ID,
  NATIVE_MINT,
  TOKEN_PROGRAM_ID,
  createCloseAccountInstruction,
  createSyncNativeInstruction,
  createMint,
  getAccount,
  getAssociatedTokenAddressSync,
  getOrCreateAssociatedTokenAccount,
  mintTo,
} from "@solana/spl-token";
import {
  Keypair,
  PublicKey,
  SystemProgram,
  Transaction,
  TransactionInstruction,
} from "@solana/web3.js";
import { Streamquest } from "../target/types/streamquest";

// Dedicated opt-in harness; never runs against a normal developer validator.
const phase6 =
  process.env.STREAMQUEST_PHASE6 === "1" ? describe : describe.skip;
phase6("Phase 6 actual local-validator/API integration", () => {
  const useNativeSol = process.env.STREAMQUEST_TEST_NATIVE_SOL === "1";
  const contributionAmount = useNativeSol ? 10_000_001n : 1_000_000n;
  const provider = anchor.AnchorProvider.env();
  anchor.setProvider(provider);
  const program = anchor.workspace.streamquest as Program<Streamquest>;
  const payer = Keypair.fromSecretKey(
    Uint8Array.from(
      JSON.parse(readFileSync(process.env.ANCHOR_WALLET!, "utf8"))
    )
  );
  const streamer = Keypair.generate(),
    verifier = Keypair.generate(),
    coordinator = Keypair.generate();
  const viewerA = Keypair.generate(),
    viewerB = Keypair.generate(),
    admin = Keypair.generate();
  const feeRecipient = Keypair.generate();
  const apiRoot = resolve("../apps/api");
  const apiUrl = "http://127.0.0.1:18066";
  const cookies = new Map<string, string>();
  const signatures: Record<string, string[]> = {};
  const results: Record<string, unknown>[] = [];
  let server: ChildProcess;
  let worker: ChildProcess;
  let mint: PublicKey, streamerToken: PublicKey, feeToken: PublicKey;
  const tokens = new Map<string, PublicKey>();
  const [config] = PublicKey.findProgramAddressSync(
    [Buffer.from("config")],
    program.programId
  );
  const bn = (n: number) => new BN(n);
  const sleep = (ms: number) => new Promise((done) => setTimeout(done, ms));
  const helper = (action: string, payload?: string) => {
    const child = spawnSync(
      `${apiRoot}/.venv-linux/bin/python`,
      [
        "scripts/phase6_fixture_tools.py",
        action,
        ...(payload ? [payload] : []),
      ],
      { cwd: apiRoot, env: process.env, encoding: "utf8", timeout: 120000 }
    );
    if (child.status !== 0)
      throw new Error(`Fixture helper: ${child.stdout} ${child.stderr}`);
    return child.stdout.trim();
  };
  async function request(
    path: string,
    wallet: Keypair,
    body?: unknown,
    extra?: RequestInit
  ): Promise<any> {
    const response = await fetch(`${apiUrl}/api/v1${path}`, {
      method: body === undefined ? "GET" : "POST",
      ...extra,
      headers: {
        connection: "close",
        "content-type": "application/json",
        cookie: cookies.get(wallet.publicKey.toBase58()) ?? "",
        ...extra?.headers,
      },
      body: body === undefined ? extra?.body : JSON.stringify(body),
    });
    const data = (await response.json()) as any;
    if (!response.ok)
      throw new Error(`${path}: ${response.status} ${JSON.stringify(data)}`);
    const cookie = response.headers.get("set-cookie");
    if (cookie) cookies.set(wallet.publicKey.toBase58(), cookie.split(";")[0]);
    return data.data;
  }
  async function login(wallet: Keypair) {
    const challenge = await request("/auth/challenge", wallet, {
      wallet: wallet.publicKey.toBase58(),
      cluster: "localnet",
    });
    const key = createPrivateKey({
      key: Buffer.concat([
        Buffer.from("302e020100300506032b657004220420", "hex"),
        Buffer.from(wallet.secretKey.slice(0, 32)),
      ]),
      format: "der",
      type: "pkcs8",
    });
    await request("/auth/verify", wallet, {
      wallet: wallet.publicKey.toBase58(),
      message: challenge.message,
      signature: anchor.utils.bytes.bs58.encode(
        sign(null, Buffer.from(challenge.message), key)
      ),
    });
  }
  async function finalized(signature: string, label: string) {
    const deadline = Date.now() + 60000;
    while (Date.now() < deadline) {
      const status = (
        await provider.connection.getSignatureStatuses([signature], {
          searchTransactionHistory: true,
        })
      ).value[0];
      if (status?.err) throw new Error(JSON.stringify(status.err));
      if (status?.confirmationStatus === "finalized") {
        (signatures[label] ??= []).push(signature);
        return signature;
      }
      await sleep(300);
    }
    throw new Error(`Uncertain transaction ${signature}; not resubmitting`);
  }
  async function reconcile(path: string, wallet: Keypair, body: any) {
    for (let i = 0; i < 60; i++) {
      const data = await request(path, wallet, body);
      if (data.status === "finalized") return data;
      expect(data.status).equal("pending");
      await sleep(500);
    }
    throw new Error(`Finalized RPC unavailable: ${path}`);
  }
  async function prepared(path: string, wallet: Keypair, body: any = {}) {
    const value = await request(`${path}/prepare`, wallet, body);
    const tx = new Transaction().add(
      new TransactionInstruction({
        programId: new PublicKey(value.program_id),
        keys: value.instruction.accounts.map((k: any) => ({
          pubkey: new PublicKey(k.pubkey),
          isSigner: k.is_signer,
          isWritable: k.is_writable,
        })),
        data: Buffer.from(value.instruction.data_base64, "base64"),
      })
    );
    const latest = await provider.connection.getLatestBlockhash("confirmed");
    tx.feePayer = wallet.publicKey;
    tx.recentBlockhash = latest.blockhash;
    tx.sign(wallet);
    const sig = await provider.connection.sendRawTransaction(tx.serialize(), {
      preflightCommitment: "confirmed",
      maxRetries: 0,
    });
    await finalized(sig, path);
    const result = await reconcile(`${path}/reconcile`, wallet, {
      ...body,
      signature: sig,
    });
    expect(
      (
        await reconcile(`${path}/reconcile`, wallet, {
          ...body,
          signature: sig,
        })
      ).quest_status
    ).equal(result.quest_status);
    return result;
  }
  const contribution = (quest: PublicKey, wallet: Keypair) =>
    PublicKey.findProgramAddressSync(
      [
        Buffer.from("contribution"),
        quest.toBuffer(),
        wallet.publicKey.toBuffer(),
      ],
      program.programId
    )[0];
  async function waitUntil(time: number) {
    while (Date.now() < time * 1000 + 1000) await sleep(500);
  }

  before(async () => {
    expect(process.env.STREAMQUEST_DATABASE_URL).contains("/streamquest_test");
    expect(provider.connection.rpcEndpoint).equal("http://127.0.0.1:18899");
    for (const wallet of [
      payer,
      streamer,
      verifier,
      coordinator,
      viewerA,
      viewerB,
      admin,
    ]) {
      await finalized(
        await provider.connection.requestAirdrop(wallet.publicKey, 2000000000),
        "airdrop"
      );
    }
    mint = useNativeSol
      ? NATIVE_MINT
      : await createMint(provider.connection, payer, payer.publicKey, null, 6);
    for (const wallet of [viewerA, viewerB, streamer, feeRecipient]) {
      const token = (
        await getOrCreateAssociatedTokenAccount(
          provider.connection,
          payer,
          mint,
          wallet.publicKey
        )
      ).address;
      tokens.set(wallet.publicKey.toBase58(), token);
      if (!useNativeSol && (wallet === viewerA || wallet === viewerB))
        await mintTo(provider.connection, payer, mint, token, payer, 50000000n);
    }
    streamerToken = tokens.get(streamer.publicKey.toBase58())!;
    feeToken = tokens.get(feeRecipient.publicKey.toBase58())!;
    const [programData] = PublicKey.findProgramAddressSync(
      [program.programId.toBuffer()],
      new PublicKey("BPFLoaderUpgradeab1e11111111111111111111111")
    );
    await finalized(
      await program.methods
        .initializeConfig(
          verifier.publicKey,
          coordinator.publicKey,
          feeRecipient.publicKey,
          250
        )
        .accountsPartial({
          admin: payer.publicKey,
          program: program.programId,
          programData,
          config,
          rewardMint: mint,
          systemProgram: SystemProgram.programId,
        })
        .rpc(),
      "config"
    );
    Object.assign(process.env, {
      STREAMQUEST_REWARD_MINT: mint.toBase58(),
      STREAMQUEST_VERIFIER_WALLET: verifier.publicKey.toBase58(),
      STREAMQUEST_COORDINATOR_WALLET: coordinator.publicKey.toBase58(),
    });
    server = spawn(
      `${apiRoot}/.venv-linux/bin/uvicorn`,
      [
        "app.main:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        "18066",
      ],
      { cwd: apiRoot, env: process.env, stdio: ["ignore", "ignore", "inherit"] }
    );
    for (let i = 0; i < 120; i++) {
      try {
        if ((await fetch(`${apiUrl}/ready`)).ok) break;
      } catch {
        /* Wait for local startup. */
      }
      await sleep(250);
    }
    for (const wallet of [
      payer,
      streamer,
      verifier,
      coordinator,
      viewerA,
      viewerB,
      admin,
    ])
      await login(wallet);
    helper(
      "roles",
      JSON.stringify({
        [streamer.publicKey.toBase58()]: "streamer",
        [admin.publicKey.toBase58()]: "admin",
      })
    );
    helper("derived-image");
    worker = spawn(
      `${apiRoot}/.venv-linux/bin/python`,
      ["-m", "app.verification_worker"],
      {
        cwd: apiRoot,
        env: process.env,
        stdio: ["ignore", "ignore", "inherit"],
      }
    );
  });
  after(async () => {
    server?.kill("SIGTERM");
    worker?.kill("SIGTERM");
    if (process.env.STREAMQUEST_PHASE6_REPORT)
      writeFileSync(
        process.env.STREAMQUEST_PHASE6_REPORT,
        JSON.stringify(
          {
            program_id: program.programId.toBase58(),
            reward_mint: mint?.toBase58(),
            rpc: provider.connection.rpcEndpoint,
            run_directory: process.env.STREAMQUEST_PHASE6_RUN_DIR,
            genesis_hash: await provider.connection.getGenesisHash(),
            signatures,
            results,
          },
          null,
          2
        )
      );
  });

  it("runs six full scenarios with actual chain balances and API projections", async () => {
    const names = [
      "single_success",
      "multiple_success",
      "failure_refunds",
      "rejection",
      "expiry",
      "manual_review",
    ];
    const cases: any[] = [];
    // All six rounds use the production 60-second server deadline; no DB clock shortcuts.
    for (let i = 0; i < names.length; i++) {
      const stream = await request("/streams", streamer, {
        title: `Phase 6 ${names[i]}`,
      });
      const now = Math.floor(Date.now() / 1000);
      const deadlines = {
        funding: now + 24,
        selection: now + 300,
        acceptance: now + 330,
        completion: now + 360,
        verification: now + 390,
      };
      const id = 6000 + i;
      const player =
        i === 2
          ? "bimbi2388"
          : i === 4
          ? "Megumin"
          : i === 5
          ? "Thomasblk2"
          : "oakesfresh";
      const rules = JSON.stringify({
        template: "RACE_WIN",
        title: names[i],
        expectedPlayerName: player,
        streamer: streamer.publicKey.toBase58(),
        streamId: stream.id,
        questId: String(id),
        deadlines,
      });
      const hash = createHash("sha256").update(rules).digest();
      const metadata = await request("/quests", payer, {
        stream_id: stream.id,
        quest_id: id,
        title: names[i],
        rules_hash: hash.toString("hex"),
        rules_json: rules,
        expected_player_name: player,
      });
      const quest = new PublicKey(metadata.onchain_address),
        vault = getAssociatedTokenAddressSync(mint, quest, true);
      await finalized(
        await program.methods
          .createQuest(
            bn(id),
            streamer.publicKey,
            [...hash],
            ...(Object.values(deadlines).map(bn) as [BN, BN, BN, BN, BN])
          )
          .accountsPartial({
            creator: payer.publicKey,
            config,
            rewardMint: mint,
            quest,
            vault,
            tokenProgram: TOKEN_PROGRAM_ID,
            associatedTokenProgram: ASSOCIATED_TOKEN_PROGRAM_ID,
            systemProgram: SystemProgram.programId,
          })
          .rpc(),
        names[i]
      );
      const contributors = i === 1 || i === 2 ? [viewerA, viewerB] : [viewerA];
      for (const wallet of contributors) {
        const intent = await request(
          "/blockchain/transactions/prepare",
          wallet,
          { quest_id: metadata.id, amount: contributionAmount.toString() }
        );
        const contributorToken = tokens.get(wallet.publicKey.toBase58())!;
        const wrapInstructions = useNativeSol
          ? [
              SystemProgram.transfer({
                fromPubkey: wallet.publicKey,
                toPubkey: contributorToken,
                lamports: contributionAmount,
              }),
              createSyncNativeInstruction(contributorToken),
            ]
          : [];
        const sig = await finalized(
          await program.methods
            .fundQuest(new BN(contributionAmount.toString()))
            .accountsPartial({
              contributor: wallet.publicKey,
              config,
              rewardMint: mint,
              quest,
              contribution: contribution(quest, wallet),
              contributorToken,
              vault,
              tokenProgram: TOKEN_PROGRAM_ID,
              systemProgram: SystemProgram.programId,
            })
            .preInstructions(wrapInstructions)
            .signers([wallet])
            .rpc(),
          names[i]
        );
        await reconcile("/blockchain/transactions/reconcile", wallet, {
          intent_id: intent.intent_id,
          signature: sig,
        });
      }
      cases.push({
        name: names[i],
        i,
        stream,
        id: metadata.id,
        quest,
        vault,
        deadlines,
        contributors,
      });
    }
    await waitUntil(Math.max(...cases.map((c) => c.deadlines.funding)));
    for (const c of cases) {
      c.round = await request(
        `/streams/${c.stream.id}/voting-round/start`,
        streamer,
        {}
      );
      await request(`/voting-rounds/${c.round.id}/vote`, viewerA, {
        quest_id: c.id,
      });
    }
    await waitUntil(
      Math.ceil(
        Math.max(...cases.map((c) => new Date(c.round.ends_at).getTime())) /
          1000
      )
    );
    for (const c of cases) {
      const closed = await request(
        `/voting-rounds/${c.round.id}/close`,
        viewerA,
        {}
      );
      expect(closed.winning_quest_id).equal(c.id);
      for (const [action, wallet] of [
        ["select", coordinator],
        [c.i === 3 ? "reject" : "accept", streamer],
      ] as const) {
        await request(`/quests/${c.id}/actions/prepare`, wallet, { action });
        const method =
          action === "select"
            ? program.methods.selectQuest().accountsPartial({
                config,
                coordinator: wallet.publicKey,
                quest: c.quest,
              })
            : action === "reject"
            ? program.methods
                .rejectQuest()
                .accountsPartial({ streamer: wallet.publicKey, quest: c.quest })
            : program.methods.acceptQuest().accountsPartial({
                streamer: wallet.publicKey,
                quest: c.quest,
              });
        const sig = await finalized(
          await method.signers([wallet]).rpc(),
          c.name
        );
        await reconcile(
          `/quests/${c.id}/actions/reconcile?action=${action}`,
          wallet,
          { signature: sig }
        );
      }
      if (c.i !== 3) {
        const filename =
          c.i === 2
            ? "gta5-race-result-gtforums.jpg"
            : c.i === 4
            ? "gta5-midrace-no-results-gtaboom.jpg"
            : c.i === 5
            ? "gta5-race-result-ibtimes.png"
            : "gta5-race-result-cfx-forum.jpeg";
        const path =
          c.i === 1
            ? `${process.env.STREAMQUEST_EVIDENCE_STORAGE_DIR}/derived-cfx-reencoded.png`
            : `${apiRoot}/tests/fixtures/real_gta/${filename}`;
        const state = await program.account.quest.fetch(c.quest);
        const capture = new Date(
          Number(state.acceptedAt.toString()) * 1000
        ).toISOString();
        await request(`/quests/${c.id}/evidence`, streamer, undefined, {
          method: "POST",
          headers: {
            "content-type": path.endsWith("png") ? "image/png" : "image/jpeg",
            "x-capture-started-at": capture,
            "x-capture-ended-at": capture,
          },
          body: readFileSync(path),
        });
        let verification;
        for (let attempt = 0; attempt < 120; attempt++) {
          verification = await request(
            `/quests/${c.id}/verification`,
            streamer
          );
          if (
            verification &&
            !["queued", "processing"].includes(verification.status)
          )
            break;
          await sleep(500);
        }
        if (!verification) throw new Error("Worker result unavailable");
        const expected =
          c.i === 2 ? "FAILURE" : c.i >= 4 ? "MANUAL_REVIEW" : "SUCCESS";
        expect(verification.result.status).equal(expected);
        if (c.i === 5)
          await request(`/quests/${c.id}/verification/review`, admin, {
            decision: "SUCCESS",
            note: "Development-only operator decision to exercise trusted manual review; screenshot itself is insufficient.",
          });
        if (c.i !== 4) await prepared(`/quests/${c.id}/verification`, verifier);
      }
      if (c.i === 4) continue; // Exercise actual on-chain accepted verification timeout below.
      const payout = c.i === 0 || c.i === 1 || c.i === 5;
      const streamerBefore = (
        await getAccount(provider.connection, streamerToken)
      ).amount;
      const feeBefore = (await getAccount(provider.connection, feeToken))
        .amount;
      if (payout) {
        const r = await prepared(`/quests/${c.id}/settlement`, viewerA, {
          action: "payout",
        });
        expect(r.quest_status).equal("paid");
        const total = BigInt(c.contributors.length) * contributionAmount,
          fee = (total * 250n) / 10000n;
        expect(
          (await getAccount(provider.connection, streamerToken)).amount -
            streamerBefore
        ).equal(total - fee);
        expect(
          (await getAccount(provider.connection, feeToken)).amount - feeBefore
        ).equal(fee);
      } else await refunds(c);
      expect((await getAccount(provider.connection, c.vault)).amount).equal(0n);
      expect((await program.account.quest.fetch(c.quest)).status).equal(
        payout ? 6 : 7
      );
      expect((await request(`/quests/${c.id}`, viewerA)).status).equal(
        payout ? "paid" : "refunded"
      );
      results.push({
        scenario: c.name,
        quest_address: c.quest.toBase58(),
        api_quest_id: c.id,
        total_base_units: (
          BigInt(c.contributors.length) * contributionAmount
        ).toString(),
        streamer_delta_base_units: (
          (await getAccount(provider.connection, streamerToken)).amount -
          streamerBefore
        ).toString(),
        fee_delta_base_units: (
          (await getAccount(provider.connection, feeToken)).amount - feeBefore
        ).toString(),
        refunds: c.refunds ?? [],
        status: "PASS",
        api_status: (await request(`/quests/${c.id}`, viewerA)).status,
        vault_base_units: "0",
      });
    }
    const c = cases[4];
    await waitUntil(c.deadlines.verification);
    await prepared(`/quests/${c.id}/verification/expire`, viewerB);
    await refunds(c);
    expect((await getAccount(provider.connection, c.vault)).amount).equal(0n);
    expect((await program.account.quest.fetch(c.quest)).status).equal(7);
    expect((await request(`/quests/${c.id}`, viewerA)).status).equal(
      "refunded"
    );
    results.push({
      scenario: c.name,
      quest_address: c.quest.toBase58(),
      api_quest_id: c.id,
      refunds: c.refunds,
      status: "PASS",
      api_status: (await request(`/quests/${c.id}`, viewerA)).status,
      vault_base_units: "0",
    });
    expect(results.length).equal(6);
    console.log(JSON.stringify(results, null, 2));
  });
  async function refunds(c: any) {
    for (const wallet of c.contributors) {
      const token = tokens.get(wallet.publicKey.toBase58())!;
      const before = (await getAccount(provider.connection, token)).amount;
      const result = await prepared(`/quests/${c.id}/settlement`, wallet, {
        action: "refund",
      });
      expect(
        (await getAccount(provider.connection, token)).amount - before
      ).equal(contributionAmount);
      (c.refunds ??= []).push({
        wallet: wallet.publicKey.toBase58(),
        delta_base_units: (
          (await getAccount(provider.connection, token)).amount - before
        ).toString(),
        api_status: result.quest_status,
      });
      const response = await fetch(
        `${apiUrl}/api/v1/quests/${c.id}/settlement/prepare`,
        {
          method: "POST",
          headers: {
            "content-type": "application/json",
            cookie: cookies.get(wallet.publicKey.toBase58())!,
          },
          body: JSON.stringify({ action: "refund" }),
        }
      );
      expect(response.status).equal(409);
    }
  }

  (useNativeSol ? it : it.skip)(
    "redeems the wrapped payout as SOL",
    async () => {
      const token = await getAccount(
        provider.connection,
        streamerToken,
        "finalized"
      );
      expect(token.amount > 0n).to.equal(true);
      const rent = token.rentExemptReserve;
      if (rent === null)
        throw new Error("The payout account must hold wrapped SOL");
      const before = BigInt(
        await provider.connection.getBalance(streamer.publicKey, "finalized")
      );
      await finalized(
        await provider.sendAndConfirm(
          new Transaction().add(
            createCloseAccountInstruction(
              streamerToken,
              streamer.publicKey,
              streamer.publicKey
            )
          ),
          [streamer]
        ),
        "redeem wrapped SOL payout"
      );
      const after = BigInt(
        await provider.connection.getBalance(streamer.publicKey, "finalized")
      );
      expect(after - before).equal(token.amount + rent);
    }
  );
});
