import {
  PublicKey,
  SystemProgram,
  Transaction,
  TransactionInstruction,
  type Connection,
  type TransactionSignature,
} from "@solana/web3.js";
import { parseBaseUnits, rewardAssetFromMint, type RewardAsset } from "@/lib/reward-assets";
import {
  ASSOCIATED_TOKEN_PROGRAM, TOKEN_PROGRAM, associatedTokenAddress,
  createAssociatedTokenAccount, syncWrappedSol,
} from "@/lib/token-instructions";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
const CREATE_QUEST_DISCRIMINATOR = Uint8Array.from([112, 49, 32, 224, 255, 173, 5, 7]);
const FUND_QUEST_DISCRIMINATOR = Uint8Array.from([142, 82, 156, 28, 227, 44, 159, 40]);

type MessageSigner = {
  publicKey: PublicKey | null;
  signMessage?: (message: Uint8Array) => Promise<Uint8Array>;
};

export type WalletSigner = MessageSigner & {
  sendTransaction: (transaction: Transaction, connection: Connection) => Promise<TransactionSignature>;
};

type ApiResponse<T> = { data: T };
type BlockchainConfig = { cluster: string; program_id: string; reward_mint: string };

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    credentials: "include",
    headers: { "content-type": "application/json", ...init?.headers },
  });
  const body = await response.json().catch(() => null) as { detail?: string; data?: T } | null;
  if (!response.ok) throw new Error(body?.detail || `StreamQuest API request failed (${response.status})`);
  return body?.data as T;
}

function encodeBase58(bytes: Uint8Array) {
  const alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
  let value = BigInt(0);
  for (const byte of bytes) value = value * BigInt(256) + BigInt(byte);
  let encoded = "";
  while (value > BigInt(0)) {
    const remainder = Number(value % BigInt(58));
    encoded = alphabet[remainder] + encoded;
    value /= BigInt(58);
  }
  for (const byte of bytes) {
    if (byte !== 0) break;
    encoded = `1${encoded}`;
  }
  return encoded || "1";
}

export async function ensureAuthenticated(wallet: MessageSigner) {
  if (!wallet.publicKey || !wallet.signMessage) throw new Error("Connect a wallet that supports message signing first.");
  const me = await fetch(`${API_URL}/auth/me`, { credentials: "include" });
  if (me.ok) {
    const body = await me.json() as ApiResponse<{ wallet: string }>;
    if (body.data.wallet === wallet.publicKey.toBase58()) return;
  }

  const cluster = process.env.NEXT_PUBLIC_SOLANA_NETWORK || "localnet";
  const challenge = await api<{ message: string }>("/auth/challenge", {
    method: "POST",
    body: JSON.stringify({ wallet: wallet.publicKey.toBase58(), cluster }),
  });
  const signedMessage = await wallet.signMessage(new TextEncoder().encode(challenge.message));
  await api<{ authenticated: boolean }>("/auth/verify", {
    method: "POST",
    body: JSON.stringify({
      wallet: wallet.publicKey.toBase58(),
      message: challenge.message,
      signature: encodeBase58(signedMessage),
    }),
  });
}

function u64le(value: bigint) {
  const bytes = new Uint8Array(8);
  new DataView(bytes.buffer).setBigUint64(0, value, true);
  return bytes;
}

function i64le(value: number) {
  const bytes = new Uint8Array(8);
  new DataView(bytes.buffer).setBigInt64(0, BigInt(value), true);
  return bytes;
}

function concat(...parts: Uint8Array[]) {
  const output = new Uint8Array(parts.reduce((length, part) => length + part.length, 0));
  let offset = 0;
  for (const part of parts) {
    output.set(part, offset);
    offset += part.length;
  }
  return output;
}

function randomQuestId() {
  const bytes = crypto.getRandomValues(new Uint8Array(8));
  bytes[0] &= 0x7f; // Quest IDs also need to fit PostgreSQL's signed bigint.
  let value = BigInt(0);
  for (const byte of bytes) value = (value << BigInt(8)) | BigInt(byte);
  return value || BigInt(1);
}

async function hashRules(value: string) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return new Uint8Array(digest);
}

function explorerUrl(signature: string, cluster: string, endpoint: string) {
  const query = cluster === "localnet"
    ? `cluster=custom&customUrl=${encodeURIComponent(endpoint)}`
    : `cluster=${encodeURIComponent(cluster)}`;
  return `https://explorer.solana.com/tx/${signature}?${query}`;
}

async function sendFinalized(
  wallet: WalletSigner,
  connection: Connection,
  transaction: Transaction,
  onSignature: (signature: string) => void,
) {
  if (!wallet.publicKey) throw new Error("Wallet disconnected before signing.");
  const blockhash = await connection.getLatestBlockhash("confirmed");
  transaction.feePayer = wallet.publicKey;
  transaction.recentBlockhash = blockhash.blockhash;
  const signature = await wallet.sendTransaction(transaction, connection);
  onSignature(signature);
  const result = await connection.confirmTransaction({ ...blockhash, signature }, "finalized");
  if (result.value.err) throw new Error(`Transaction ${signature} failed on chain: ${JSON.stringify(result.value.err)}`);
  return signature;
}

export type QuestProgress = { step: string; signature?: string; explorerUrl?: string };

export async function createAndFundQuest(
  wallet: WalletSigner,
  connection: Connection,
  streamId: string,
  title: string,
  playerName: string,
  amountText: string,
  rewardAsset: RewardAsset,
  onProgress: (progress: QuestProgress) => void,
  additionalRules = "",
) {
  if (!wallet.publicKey) throw new Error("Connect a Solana wallet first.");
  if (!streamId) throw new Error("Open a GTA V broadcast before creating a quest.");
  const amount = parseBaseUnits(amountText, rewardAsset);
  await ensureAuthenticated(wallet);
  onProgress({ step: "Loading program and stream configuration" });

  const [config, stream] = await Promise.all([
    api<BlockchainConfig>("/blockchain/config"),
    api<{ id: string; streamer_wallet: string }>(`/streams/${encodeURIComponent(streamId)}`),
  ]);
  const programId = new PublicKey(config.program_id);
  const rewardMint = new PublicKey(config.reward_mint);
  if (config.cluster !== (process.env.NEXT_PUBLIC_SOLANA_NETWORK || "localnet") ||
      rewardAssetFromMint(config.reward_mint) !== rewardAsset) {
    throw new Error("The reward network or asset changed. Reload the room before funding.");
  }
  const streamer = new PublicKey(stream.streamer_wallet);
  const creator = wallet.publicKey;
  const questId = randomQuestId();
  const questIdText = questId.toString();
  const now = Math.floor(Date.now() / 1000);
  const deadlines = {
    funding: now + 3600,
    selection: now + 4200,
    acceptance: now + 4500,
    completion: now + 76500,
    verification: now + 162900,
  };
  const rules = JSON.stringify({
    template: "RACE_WIN",
    title: title.trim(),
    expectedPlayerName: playerName.trim() || null,
    streamer: streamer.toBase58(),
    streamId,
    questId: questIdText,
    deadlines,
    ...(additionalRules.trim() && { additionalRules: additionalRules.trim() }),
  });
  const rulesDigest = await hashRules(rules);
  const rulesHashHex = Array.from(rulesDigest, (byte) => byte.toString(16).padStart(2, "0")).join("");
  const [expectedQuest] = PublicKey.findProgramAddressSync(
    [new TextEncoder().encode("quest"), creator.toBytes(), u64le(questId)],
    programId,
  );
  const [configAddress] = PublicKey.findProgramAddressSync([new TextEncoder().encode("config")], programId);
  const vault = associatedTokenAddress(expectedQuest, rewardMint);

  onProgress({ step: "Registering quest metadata" });
  const registered = await api<{ id: string; onchain_address: string }>("/quests", {
    method: "POST",
    body: JSON.stringify({
      stream_id: streamId,
      quest_id: questIdText,
      title: title.trim(),
      rules_hash: rulesHashHex,
      rules_json: rules,
      expected_player_name: playerName.trim() || null,
    }),
  });
  if (!new PublicKey(registered.onchain_address).equals(expectedQuest)) {
    throw new Error("API quest address did not match the wallet-derived program address.");
  }

  const createData = concat(
    CREATE_QUEST_DISCRIMINATOR,
    u64le(questId),
    streamer.toBytes(),
    rulesDigest,
    i64le(deadlines.funding),
    i64le(deadlines.selection),
    i64le(deadlines.acceptance),
    i64le(deadlines.completion),
    i64le(deadlines.verification),
  );
  const createInstruction = new TransactionInstruction({
    programId,
    keys: [
      { pubkey: creator, isSigner: true, isWritable: true },
      { pubkey: configAddress, isSigner: false, isWritable: false },
      { pubkey: rewardMint, isSigner: false, isWritable: false },
      { pubkey: expectedQuest, isSigner: false, isWritable: true },
      { pubkey: vault, isSigner: false, isWritable: true },
      { pubkey: TOKEN_PROGRAM, isSigner: false, isWritable: false },
      { pubkey: ASSOCIATED_TOKEN_PROGRAM, isSigner: false, isWritable: false },
      { pubkey: SystemProgram.programId, isSigner: false, isWritable: false },
    ],
    data: createData as Buffer,
  });

  onProgress({ step: "Waiting for wallet signature to create quest" });
  const endpoint = process.env.NEXT_PUBLIC_SOLANA_RPC_URL || "http://127.0.0.1:8899";
  const createSignature = await sendFinalized(
    wallet,
    connection,
    new Transaction().add(createInstruction),
    (signature) => onProgress({
      step: "Quest transaction submitted; waiting for finalized status",
      signature,
      explorerUrl: explorerUrl(signature, config.cluster, endpoint),
    }),
  );
  onProgress({
    step: `Quest created and finalized; preparing ${rewardAsset} funding`,
    signature: createSignature,
    explorerUrl: explorerUrl(createSignature, config.cluster, endpoint),
  });

  const intent = await api<{
    intent_id: string;
    quest: string;
    contribution: string;
    vault: string;
    mint: string;
    amount_base_units: string;
  }>("/blockchain/transactions/prepare", {
    method: "POST",
    body: JSON.stringify({ quest_id: registered.id, amount: amount.toString() }),
  });
  if (intent.amount_base_units !== amount.toString()) throw new Error("Funding intent amount did not match the requested amount.");

  const mint = new PublicKey(intent.mint);
  const questAddress = new PublicKey(intent.quest);
  const contribution = new PublicKey(intent.contribution);
  const preparedVault = new PublicKey(intent.vault);
  const [expectedContribution] = PublicKey.findProgramAddressSync(
    [new TextEncoder().encode("contribution"), expectedQuest.toBytes(), creator.toBytes()],
    programId,
  );
  if (!mint.equals(rewardMint) || !questAddress.equals(expectedQuest) || !preparedVault.equals(vault) ||
      !contribution.equals(expectedContribution)) {
    throw new Error("Funding accounts do not match the quest and configured reward mint.");
  }
  const contributorToken = associatedTokenAddress(creator, mint);
  const fundData = concat(FUND_QUEST_DISCRIMINATOR, u64le(amount));
  const fundInstruction = new TransactionInstruction({
    programId,
    keys: [
      { pubkey: creator, isSigner: true, isWritable: true },
      { pubkey: configAddress, isSigner: false, isWritable: false },
      { pubkey: mint, isSigner: false, isWritable: false },
      { pubkey: questAddress, isSigner: false, isWritable: true },
      { pubkey: contribution, isSigner: false, isWritable: true },
      { pubkey: contributorToken, isSigner: false, isWritable: true },
      { pubkey: preparedVault, isSigner: false, isWritable: true },
      { pubkey: TOKEN_PROGRAM, isSigner: false, isWritable: false },
      { pubkey: SystemProgram.programId, isSigner: false, isWritable: false },
    ],
    data: fundData as Buffer,
  });

  const fundingTransaction = new Transaction();
  if (rewardAsset === "SOL") {
    fundingTransaction.add(
      createAssociatedTokenAccount(creator, creator, mint),
      SystemProgram.transfer({ fromPubkey: creator, toPubkey: contributorToken, lamports: amount }),
      syncWrappedSol(contributorToken),
    );
  }
  fundingTransaction.add(fundInstruction);
  onProgress({ step: `Waiting for wallet signature to fund with ${rewardAsset}` });
  const fundingSignature = await sendFinalized(
    wallet,
    connection,
    fundingTransaction,
    (signature) => onProgress({
      step: "Funding transaction submitted; waiting for finalized status",
      signature,
      explorerUrl: explorerUrl(signature, config.cluster, endpoint),
    }),
  );

  onProgress({
    step: "Funding finalized; reconciling with StreamQuest API",
    signature: fundingSignature,
    explorerUrl: explorerUrl(fundingSignature, config.cluster, endpoint),
  });
  for (let attempt = 0; attempt < 15; attempt += 1) {
    const reconciled = await api<{ status: string; signature: string }>("/blockchain/transactions/reconcile", {
      method: "POST",
      body: JSON.stringify({ intent_id: intent.intent_id, signature: fundingSignature }),
    });
    if (reconciled.status === "finalized") {
      return {
        questId: registered.id,
        createSignature,
        createExplorerUrl: explorerUrl(createSignature, config.cluster, endpoint),
        fundingSignature,
        explorerUrl: explorerUrl(fundingSignature, config.cluster, endpoint),
      };
    }
    await new Promise((resolve) => window.setTimeout(resolve, 2000));
  }
  throw new Error(`Funding is finalized on chain but API reconciliation is pending. Signature: ${fundingSignature}`);
}
