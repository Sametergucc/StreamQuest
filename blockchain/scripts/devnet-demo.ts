/** Recorded-fixture Devnet demo. Never targets mainnet or invents financial/OCR state. */
import * as anchor from "@anchor-lang/core";
import { BN, Program } from "@anchor-lang/core";
import {
  ComputeBudgetProgram,
  Keypair,
  PublicKey,
  SystemProgram,
  Transaction,
  TransactionInstruction,
} from "@solana/web3.js";
import {
  ASSOCIATED_TOKEN_PROGRAM_ID,
  NATIVE_MINT,
  TOKEN_PROGRAM_ID,
  createCloseAccountInstruction,
  createSyncNativeInstruction,
  getAccount,
  getAssociatedTokenAddressSync,
} from "@solana/spl-token";
import { createHash, createPrivateKey, sign } from "crypto";
import {
  closeSync,
  existsSync,
  fsyncSync,
  openSync,
  readFileSync,
  renameSync,
  writeFileSync,
} from "fs";
import { resolve } from "path";
import { spawn, spawnSync, ChildProcess } from "child_process";
import { Streamquest } from "../target/types/streamquest";

type Receipt = {
  label: string;
  signature: string;
  status: "signed" | "finalized" | "expired_unseen";
  recent_blockhash?: string;
  last_valid_block_height?: number;
  signed_at: string;
  finalized_at?: string;
  observed_finality_ms?: number;
  slot?: number;
  explorer: string;
};
type DemoResult = {
  scenario: string;
  api_quest_id: string;
  quest_address: string;
  status: "paid" | "refunded";
  elapsed_ms: number;
  vault_base_units: string;
  streamer_delta_base_units: string;
  refunds: { wallet: string; delta_base_units: string }[];
};
type RecoveryProof = {
  cluster: string;
  program_id: string;
  reward_mint: string;
  signature: string;
  expiry_confirmed: boolean;
  expiry_guard: { blockhash: string; last_valid_block_height: number };
  guard_finalized_height: number;
  success_quest_id: string;
  quest_address: string;
  streamer_before_payout_base_units: string;
};
const solDemo = process.env.STREAMQUEST_DEVNET_SOL_DEMO === "1";
const base = resolve(solDemo ? "var/private-devnet-sol" : "var/private-devnet");
const bootstrapFile = solDemo
  ? "DEVNET_SOL_BOOTSTRAP.json"
  : "DEVNET_BOOTSTRAP.json";
const resultsFile = solDemo
  ? "DEVNET_SOL_DEMO_RESULTS.json"
  : "DEVNET_DEMO_RESULTS.json";
const journalPath = `${base}/demo-journal.json`;
const apiRoot = resolve("../apps/api");
const apiPort = solDemo ? "18078" : "18077";
const apiUrl = `http://127.0.0.1:${apiPort}`;
const connection = new anchor.web3.Connection(
  "https://api.devnet.solana.com",
  "finalized"
);
const cookies = new Map<string, string>();
const journal: {
  cluster: "devnet";
  evidence_mode: "recorded_fixture_replay";
  capture_timestamp_scope: "demo_replay_window_not_original_gameplay";
  status: "in_progress" | "complete" | "needs_inspection";
  receipts: Receipt[];
  results: DemoResult[];
  program_id?: string;
  reward_mint?: string;
  watch_stream_id?: string;
  started_at: string;
  completed_at?: string;
  recovered_expired_signature?: string;
} = {
  cluster: "devnet",
  evidence_mode: "recorded_fixture_replay",
  capture_timestamp_scope: "demo_replay_window_not_original_gameplay",
  status: "in_progress",
  receipts: [],
  results: [],
  started_at: new Date().toISOString(),
};
let api: ChildProcess | undefined;
let worker: ChildProcess | undefined;
let journalOwned = false;
const sleep = (ms: number) => new Promise((done) => setTimeout(done, ms));
function save() {
  const temporary = `${journalPath}.tmp`;
  const handle = openSync(temporary, "w", 0o600);
  try {
    writeFileSync(handle, JSON.stringify(journal, null, 2));
    fsyncSync(handle);
  } finally {
    closeSync(handle);
  }
  renameSync(temporary, journalPath);
}
function check(value: unknown, message: string): asserts value {
  if (!value) throw new Error(message);
}
function key(name: string) {
  const folder =
    solDemo && name === "deployer" ? resolve("var/private-devnet") : base;
  const path = `${folder}/${name}-keypair.json`;
  check(
    existsSync(path),
    `Missing bootstrap signer ${name}; run the reviewed bootstrap first`
  );
  return Keypair.fromSecretKey(
    Uint8Array.from(JSON.parse(readFileSync(path, "utf8")))
  );
}
async function request<T = any>(
  path: string,
  wallet: Keypair,
  body?: unknown,
  extra?: RequestInit
): Promise<T> {
  const response = await fetch(`${apiUrl}/api/v1${path}`, {
    method: body === undefined ? "GET" : "POST",
    ...extra,
    signal: AbortSignal.timeout(30000),
    headers: {
      connection: "close",
      "content-type": "application/json",
      cookie: cookies.get(wallet.publicKey.toBase58()) ?? "",
      ...extra?.headers,
    },
    body: body === undefined ? extra?.body : JSON.stringify(body),
  });
  const data = (await response.json()) as { data: T; detail?: string };
  check(
    response.ok,
    `${path}: HTTP ${response.status}: ${data.detail ?? "request failed"}`
  );
  const cookie = response.headers.get("set-cookie");
  if (cookie) cookies.set(wallet.publicKey.toBase58(), cookie.split(";")[0]);
  return data.data;
}
async function login(wallet: Keypair) {
  const challenge = await request<{ message: string }>(
    "/auth/challenge",
    wallet,
    { wallet: wallet.publicKey.toBase58(), cluster: "devnet" }
  );
  const privateKey = createPrivateKey({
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
      sign(null, Buffer.from(challenge.message), privateKey)
    ),
  });
}
async function send(
  instruction: TransactionInstruction | TransactionInstruction[],
  wallet: Keypair,
  label: string
): Promise<string> {
  const latest = await connection.getLatestBlockhash("confirmed");
  const transaction = new Transaction({
    feePayer: wallet.publicKey,
    recentBlockhash: latest.blockhash,
  });
  if (solDemo) {
    transaction.add(
      ComputeBudgetProgram.setComputeUnitPrice({ microLamports: 1_000n })
    );
  }
  transaction.add(
    ...(Array.isArray(instruction) ? instruction : [instruction])
  );
  transaction.sign(wallet);
  check(
    transaction.signature,
    "Signed transaction did not provide a signature"
  );
  const signature = anchor.utils.bytes.bs58.encode(transaction.signature);
  const signedAt = Date.now();
  const receipt: Receipt = {
    label,
    signature,
    status: "signed",
    recent_blockhash: latest.blockhash,
    last_valid_block_height: latest.lastValidBlockHeight,
    signed_at: new Date(signedAt).toISOString(),
    explorer: `https://explorer.solana.com/tx/${signature}?cluster=devnet`,
  };
  // Persist the known signature BEFORE submission. Interrupted runs cannot silently create replacements.
  journal.receipts.push(receipt);
  save();
  const returned = await connection.sendRawTransaction(
    transaction.serialize(),
    { preflightCommitment: "confirmed", maxRetries: 0 }
  );
  check(
    returned === signature,
    "RPC returned an unexpected transaction signature"
  );
  const end = Date.now() + 180000;
  while (Date.now() < end) {
    const state = (
      await connection.getSignatureStatuses([signature], {
        searchTransactionHistory: true,
      })
    ).value[0];
    check(!state?.err, `Transaction ${signature} failed on chain`);
    if (state?.confirmationStatus === "finalized") {
      receipt.status = "finalized";
      receipt.slot = state.slot;
      receipt.finalized_at = new Date().toISOString();
      // Polling observation includes client/RPC delay; this is not exact network latency.
      receipt.observed_finality_ms = Date.now() - signedAt;
      save();
      return signature;
    }
    await sleep(1500);
  }
  throw new Error(
    `Finality uncertain for ${signature}; inspect the journal, do not resubmit`
  );
}
async function reconcile(path: string, wallet: Keypair, body: object) {
  for (let attempt = 0; attempt < 60; attempt++) {
    const value = await request(path, wallet, body);
    if (value.status === "finalized") return value;
    check(value.status === "pending", "Unexpected reconciliation result");
    await sleep(1500);
  }
  throw new Error(
    `Finalized RPC data unavailable for ${path}; inspect existing signatures`
  );
}
async function prepared(path: string, wallet: Keypair, body: object = {}) {
  const result = await request(path + "/prepare", wallet, body);
  const instruction = new TransactionInstruction({
    programId: new PublicKey(result.program_id),
    keys: result.instruction.accounts.map((k: any) => ({
      pubkey: new PublicKey(k.pubkey),
      isSigner: k.is_signer,
      isWritable: k.is_writable,
    })),
    data: Buffer.from(result.instruction.data_base64, "base64"),
  });
  const signature = await send(instruction, wallet, path);
  return reconcile(path + "/reconcile", wallet, { ...body, signature });
}
async function main() {
  const resume = process.argv.includes("--resume-expired-success");
  check(
    !solDemo || !resume,
    "Use separate finalized inspection for the SOL journal"
  );
  let recovery: RecoveryProof | undefined;
  check(
    process.env.STREAMQUEST_SOLANA_CLUSTER === "devnet",
    "Explicit Devnet configuration required"
  );
  check(
    process.env.STREAMQUEST_SOLANA_RPC_URL === "https://api.devnet.solana.com",
    "Official Devnet endpoint required"
  );
  check(
    process.env.STREAMQUEST_DATABASE_URL ===
      (solDemo
        ? "postgresql+psycopg://streamquest@127.0.0.1:55449/streamquest_devnet_sol"
        : "postgresql+psycopg://streamquest@127.0.0.1:55447/streamquest_devnet_demo"),
    "Dedicated demo database required"
  );
  check(
    resume || !existsSync(journalPath),
    "A demo journal already exists. Inspect its signatures/state; do not automatically start another funded run"
  );
  const bootstrapPath = resolve("../docs", bootstrapFile);
  check(
    existsSync(bootstrapPath),
    "Deploy and bootstrap Devnet first; no public mint exists yet"
  );
  const bootstrap = JSON.parse(readFileSync(bootstrapPath, "utf8"));
  if (resume) {
    check(existsSync(journalPath), "No existing journal to recover");
    const existing = JSON.parse(readFileSync(journalPath, "utf8"));
    check(
      existing.status === "needs_inspection" && existing.results.length === 0,
      "Inspect this journal; the targeted recovery expects the interrupted first payout"
    );
    Object.assign(journal, existing);
    recovery = JSON.parse(
      readFileSync(resolve("../docs/DEVNET_DEMO_RECOVERY.json"), "utf8")
    ) as RecoveryProof;
  }
  check(
    (await connection.getGenesisHash()) ===
      "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG",
    "RPC is not Devnet"
  );
  const payer = key("deployer"),
    streamer = key("streamer"),
    verifier = key("verifier"),
    coordinator = key("coordinator"),
    viewerA = key("viewer-a"),
    viewerB = key("viewer-b");
  const programId = key("program").publicKey;
  check(
    programId.toBase58() === bootstrap.program_id,
    "Bootstrap program does not match the prepared keys"
  );
  const mint = new PublicKey(bootstrap.reward_mint);
  check(
    solDemo === mint.equals(NATIVE_MINT),
    "Bootstrap reward asset does not match the selected demo"
  );
  const provider = new anchor.AnchorProvider(
    connection,
    new anchor.Wallet(payer),
    { commitment: "finalized", preflightCommitment: "confirmed" }
  );
  const program = new Program<Streamquest>(
    {
      ...JSON.parse(readFileSync("target/idl/streamquest.json", "utf8")),
      address: programId.toBase58(),
    } as Streamquest,
    provider
  );
  const [config] = PublicKey.findProgramAddressSync(
    [Buffer.from("config")],
    programId
  );
  const platform = await program.account.platformConfig.fetch(config);
  check(
    platform.rewardMint.equals(mint) &&
      platform.authorizedVerifier.equals(verifier.publicKey) &&
      platform.coordinator.equals(coordinator.publicKey) &&
      platform.platformFeeBps === 0,
    "Unexpected finalized Devnet config"
  );
  Object.assign(process.env, {
    STREAMQUEST_PROGRAM_ID: programId.toBase58(),
    STREAMQUEST_REWARD_MINT: mint.toBase58(),
    STREAMQUEST_VERIFIER_WALLET: verifier.publicKey.toBase58(),
    STREAMQUEST_COORDINATOR_WALLET: coordinator.publicKey.toBase58(),
  });
  if (resume) {
    check(
      recovery &&
        recovery.cluster === "devnet" &&
        recovery.expiry_confirmed &&
        recovery.program_id === programId.toBase58() &&
        recovery.reward_mint === mint.toBase58() &&
        journal.program_id === programId.toBase58() &&
        journal.reward_mint === mint.toBase58(),
      "Recovery proof does not match this actual deployment"
    );
    const guard = JSON.parse(
      readFileSync(`${base}/demo-expiry-guard.json`, "utf8")
    );
    check(
      guard.signature === recovery.signature &&
        guard.blockhash === recovery.expiry_guard.blockhash &&
        guard.last_valid_block_height ===
          recovery.expiry_guard.last_valid_block_height,
      "Private expiry marker does not match the inspected report"
    );
    check(
      (await connection.getBlockHeight("finalized")) >
        guard.last_valid_block_height &&
        !(
          await connection.isBlockhashValid(guard.blockhash, {
            commitment: "finalized",
          })
        ).value,
      "The post-interruption expiry marker is still valid"
    );
    check(
      (
        await connection.getSignatureStatuses([recovery.signature], {
          searchTransactionHistory: true,
        })
      ).value[0] === null &&
        (await connection.getTransaction(recovery.signature, {
          commitment: "finalized",
          maxSupportedTransactionVersion: 0,
        })) === null,
      "Original transaction became visible; reconcile it rather than signing a replacement"
    );
    const old = journal.receipts.find(
      (item) => item.signature === recovery!.signature
    );
    check(
      old?.status === "signed",
      "Recovery signature is not the interrupted pending receipt"
    );
    writeFileSync(
      `${base}/demo-journal-before-recovery.json`,
      readFileSync(journalPath),
      { flag: "wx", mode: 0o600 }
    );
    old.status = "expired_unseen";
    journal.recovered_expired_signature = old.signature;
    journal.status = "in_progress";
    save();
  }
  journal.program_id = programId.toBase58();
  journal.reward_mint = mint.toBase58();
  if (!resume) {
    writeFileSync(journalPath, JSON.stringify(journal, null, 2), {
      flag: "wx",
      mode: 0o600,
    });
  }
  journalOwned = true;
  api = spawn(
    `${apiRoot}/.venv-linux/bin/uvicorn`,
    [
      "app.main:create_app",
      "--factory",
      "--host",
      "127.0.0.1",
      "--port",
      apiPort,
    ],
    { cwd: apiRoot, env: process.env, stdio: ["ignore", "ignore", "inherit"] }
  );
  for (let i = 0; i < 120; i++) {
    try {
      if ((await fetch(apiUrl + "/ready")).ok) break;
    } catch {
      /* Wait for this local API. */
    }
    await sleep(500);
  }
  for (const wallet of [
    payer,
    streamer,
    verifier,
    coordinator,
    viewerA,
    viewerB,
  ])
    await login(wallet);
  const roles = spawnSync(
    `${apiRoot}/.venv-linux/bin/python`,
    ["scripts/devnet_demo_roles.py", streamer.publicKey.toBase58()],
    { cwd: apiRoot, env: process.env, encoding: "utf8", timeout: 60000 }
  );
  check(roles.status === 0, `Demo role provisioning failed: ${roles.stderr}`);
  worker = spawn(
    `${apiRoot}/.venv-linux/bin/python`,
    ["-m", "app.verification_worker"],
    { cwd: apiRoot, env: process.env, stdio: ["ignore", "ignore", "inherit"] }
  );
  const tokens = [viewerA, viewerB].map((w) =>
    getAssociatedTokenAddressSync(mint, w.publicKey)
  );
  const streamerToken = getAssociatedTokenAddressSync(mint, streamer.publicKey);
  const amount = 1000000n;
  if (recovery) {
    const metadata = await request(
      `/quests/${recovery.success_quest_id}`,
      viewerA
    );
    check(
      metadata.onchain_address === recovery.quest_address &&
        metadata.status === "verified_success",
      "Existing API quest no longer matches the inspected unpaid result"
    );
    const quest = new PublicKey(recovery.quest_address);
    const vault = getAssociatedTokenAddressSync(mint, quest, true);
    const current = await program.account.quest.fetch(quest);
    check(
      current.status === 4 &&
        current.rewardMint.equals(mint) &&
        current.streamer.equals(streamer.publicKey) &&
        current.totalFunded.toString() === "2000000" &&
        (await getAccount(connection, vault)).amount === amount * 2n,
      "Original escrow is no longer the inspected unpaid verified-success quest"
    );
    const before = (await getAccount(connection, streamerToken)).amount;
    check(
      before.toString() === recovery.streamer_before_payout_base_units,
      "Streamer balance changed since inspection; inspect before replacement"
    );
    const settled = await prepared(
      `/quests/${metadata.id}/settlement`,
      viewerA,
      { action: "payout" }
    );
    const after = (await getAccount(connection, streamerToken)).amount;
    const final = (await getAccount(connection, vault)).amount;
    check(
      settled.quest_status === "paid" &&
        after - before === amount * 2n &&
        final === 0n &&
        (await program.account.quest.fetch(quest)).status === 6 &&
        (await request(`/quests/${metadata.id}`, viewerA)).status === "paid",
      "Recovered payout does not match exact finalized balances and terminal state"
    );
    journal.results.push({
      scenario: "success",
      api_quest_id: metadata.id,
      quest_address: quest.toBase58(),
      status: "paid",
      elapsed_ms: Date.now() - Date.parse(journal.started_at),
      vault_base_units: final.toString(),
      streamer_delta_base_units: (after - before).toString(),
      refunds: [],
    });
    save();
    console.log(
      "Original success quest paid after inspected signature expiry; existing funding and verification preserved."
    );
  }
  for (const scenario of ["success", "failure"] as const) {
    if (journal.results.some((result) => result.scenario === scenario))
      continue;
    const started = Date.now();
    const stream = await request("/streams", streamer, {
      title: solDemo
        ? `Devnet SOL demo — recorded ${scenario}`
        : `Recorded-fixture Devnet demo — ${scenario}`,
      ...(solDemo && scenario === "success"
        ? {
            game_slug: "gta5",
            broadcast_url: "https://www.youtube.com/watch?v=M7lc1UVf-VE",
          }
        : {}),
    });
    if (solDemo && scenario === "success") {
      journal.watch_stream_id = stream.id;
      save();
    }
    const questNumber = Date.now();
    const now = Math.floor(Date.now() / 1000);
    const deadlines = {
      funding: now + 180,
      selection: now + 900,
      acceptance: now + 1200,
      completion: now + 1800,
      verification: now + 2400,
    };
    const player = scenario === "success" ? "oakesfresh" : "bimbi2388";
    const title = `Recorded RACE_WIN ${scenario} demonstration`;
    const rules = JSON.stringify({
      template: "RACE_WIN",
      title,
      expectedPlayerName: player,
      streamer: streamer.publicKey.toBase58(),
      streamId: stream.id,
      questId: String(questNumber),
      deadlines,
    });
    const rulesHash = createHash("sha256").update(rules).digest();
    const metadata = await request("/quests", payer, {
      stream_id: stream.id,
      quest_id: questNumber,
      title,
      rules_hash: rulesHash.toString("hex"),
      rules_json: rules,
      expected_player_name: player,
    });
    const quest = new PublicKey(metadata.onchain_address),
      vault = getAssociatedTokenAddressSync(mint, quest, true);
    await send(
      await program.methods
        .createQuest(
          new BN(questNumber),
          streamer.publicKey,
          [...rulesHash],
          ...(Object.values(deadlines).map((v) => new BN(v)) as [
            BN,
            BN,
            BN,
            BN,
            BN
          ])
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
        .instruction(),
      payer,
      `${scenario}:create`
    );
    for (const [index, wallet] of [viewerA, viewerB].entries()) {
      const intent = await request("/blockchain/transactions/prepare", wallet, {
        quest_id: metadata.id,
        amount: amount.toString(),
      });
      const [contribution] = PublicKey.findProgramAddressSync(
        [
          Buffer.from("contribution"),
          quest.toBuffer(),
          wallet.publicKey.toBuffer(),
        ],
        programId
      );
      const fundInstruction = await program.methods
        .fundQuest(new BN(amount.toString()))
        .accountsPartial({
          contributor: wallet.publicKey,
          config,
          rewardMint: mint,
          quest,
          contribution,
          contributorToken: tokens[index],
          vault,
          tokenProgram: TOKEN_PROGRAM_ID,
          systemProgram: SystemProgram.programId,
        })
        .instruction();
      const signature = await send(
        solDemo
          ? [
              SystemProgram.transfer({
                fromPubkey: wallet.publicKey,
                toPubkey: tokens[index],
                lamports: amount,
              }),
              createSyncNativeInstruction(tokens[index]),
              fundInstruction,
            ]
          : fundInstruction,
        wallet,
        `${scenario}:fund:${index}`
      );
      await reconcile("/blockchain/transactions/reconcile", wallet, {
        intent_id: intent.intent_id,
        signature,
      });
    }
    while (Date.now() < deadlines.funding * 1000 + 1000) await sleep(1000);
    const round = await request(
      `/streams/${stream.id}/voting-round/start`,
      streamer,
      {}
    );
    for (const wallet of [viewerA, viewerB])
      await request(`/voting-rounds/${round.id}/vote`, wallet, {
        quest_id: metadata.id,
      });
    while (Date.now() < new Date(round.ends_at).getTime() + 1000)
      await sleep(1000);
    const closed = await request(
      `/voting-rounds/${round.id}/close`,
      viewerA,
      {}
    );
    check(closed.winning_quest_id === metadata.id, "Unexpected round winner");
    for (const [action, wallet] of [
      ["select", coordinator],
      ["accept", streamer],
    ] as const) {
      await request(`/quests/${metadata.id}/actions/prepare`, wallet, {
        action,
      });
      const method =
        action === "select"
          ? program.methods
              .selectQuest()
              .accountsPartial({ config, coordinator: wallet.publicKey, quest })
          : program.methods
              .acceptQuest()
              .accountsPartial({ streamer: wallet.publicKey, quest });
      const signature = await send(
        await method.instruction(),
        wallet,
        `${scenario}:${action}`
      );
      await reconcile(
        `/quests/${metadata.id}/actions/reconcile?action=${action}`,
        wallet,
        { signature }
      );
    }
    const chain = await program.account.quest.fetch(quest);
    // Replay the attributed historical screenshot during this demo window. The journal
    // explicitly discloses that these are not original gameplay capture timestamps.
    const replayWindowTimestamp = new Date(
      Number(chain.acceptedAt.toString()) * 1000
    ).toISOString();
    const filename =
      scenario === "success"
        ? "gta5-race-result-cfx-forum.jpeg"
        : "gta5-race-result-gtforums.jpg";
    await request(`/quests/${metadata.id}/evidence`, streamer, undefined, {
      method: "POST",
      headers: {
        "content-type": "image/jpeg",
        "x-capture-started-at": replayWindowTimestamp,
        "x-capture-ended-at": replayWindowTimestamp,
      },
      body: readFileSync(`${apiRoot}/tests/fixtures/real_gta/${filename}`),
    });
    let verification;
    for (let attempt = 0; attempt < 120; attempt++) {
      verification = await request(
        `/quests/${metadata.id}/verification`,
        streamer
      );
      if (
        verification &&
        !["queued", "processing"].includes(verification.status)
      )
        break;
      await sleep(1000);
    }
    check(
      verification?.result?.status ===
        (scenario === "success" ? "SUCCESS" : "FAILURE"),
      "Real OCR did not yield the expected decision; stop for inspection instead of overriding it"
    );
    await prepared(`/quests/${metadata.id}/verification`, verifier);
    const before = (await getAccount(connection, streamerToken)).amount;
    const refunds: DemoResult["refunds"] = [];
    if (scenario === "success") {
      const receipt = await prepared(
        `/quests/${metadata.id}/settlement`,
        viewerA,
        { action: "payout" }
      );
      check(receipt.quest_status === "paid", "Payout projection mismatch");
      check(
        (await getAccount(connection, streamerToken)).amount - before ===
          amount * 2n,
        "Streamer token delta mismatch"
      );
    } else {
      for (const [index, wallet] of [viewerA, viewerB].entries()) {
        const start = (await getAccount(connection, tokens[index])).amount;
        await prepared(`/quests/${metadata.id}/settlement`, wallet, {
          action: "refund",
        });
        const delta =
          (await getAccount(connection, tokens[index])).amount - start;
        check(delta === amount, "Contributor refund delta mismatch");
        refunds.push({
          wallet: wallet.publicKey.toBase58(),
          delta_base_units: delta.toString(),
        });
      }
    }
    const final = (await getAccount(connection, vault)).amount;
    check(final === 0n, "Vault retains accounted tokens");
    const status = (await request(`/quests/${metadata.id}`, viewerA)).status;
    check(
      status === (scenario === "success" ? "paid" : "refunded"),
      "REST terminal status mismatch"
    );
    check(
      (await program.account.quest.fetch(quest)).status ===
        (scenario === "success" ? 6 : 7),
      "On-chain terminal status mismatch"
    );
    journal.results.push({
      scenario,
      api_quest_id: metadata.id,
      quest_address: quest.toBase58(),
      status,
      elapsed_ms: Date.now() - started,
      vault_base_units: final.toString(),
      streamer_delta_base_units: (
        (await getAccount(connection, streamerToken)).amount - before
      ).toString(),
      refunds,
    });
    save();
    console.log(
      `${scenario}: finalized and reconciled, ${
        Date.now() - started
      } ms including real deadlines`
    );
  }
  if (solDemo) {
    const wrapped = await getAccount(connection, streamerToken, "finalized");
    check(
      wrapped.amount === amount * 2n && wrapped.rentExemptReserve !== null,
      "Unexpected wrapped SOL payout balance or rent"
    );
    const before = BigInt(
      await connection.getBalance(streamer.publicKey, "finalized")
    );
    const signature = await send(
      createCloseAccountInstruction(
        streamerToken,
        streamer.publicKey,
        streamer.publicKey
      ),
      streamer,
      "success:unwrap"
    );
    const transaction = await connection.getTransaction(signature, {
      commitment: "finalized",
      maxSupportedTransactionVersion: 0,
    });
    const after = BigInt(
      await connection.getBalance(streamer.publicKey, "finalized")
    );
    check(
      transaction?.meta &&
        after - before ===
          wrapped.amount +
            wrapped.rentExemptReserve -
            BigInt(transaction.meta.fee),
      "Unwrapped SOL and rent did not reach the streamer"
    );
  }
  journal.status = "complete";
  journal.completed_at = new Date().toISOString();
  save();
  writeFileSync(
    resolve("../docs", resultsFile),
    JSON.stringify(journal, null, 2),
    solDemo ? { flag: "wx" } : {}
  );
  console.log(
    "Both actual Devnet settlement scenarios completed; public receipts recorded."
  );
}
main()
  .catch((error: Error) => {
    if (journalOwned) {
      journal.status = "needs_inspection";
      save();
    }
    console.error(error.message);
    process.exitCode = 1;
  })
  .finally(() => {
    worker?.kill("SIGTERM");
    api?.kill("SIGTERM");
  });
