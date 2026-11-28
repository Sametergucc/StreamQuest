import {
  PublicKey,
  Transaction,
  TransactionInstruction,
  type Connection,
  type TransactionSignature,
} from "@solana/web3.js";
import { ensureAuthenticated, type WalletSigner } from "@/lib/quest-transactions";
import { Buffer } from "buffer";
import type { GameSlug } from "@/lib/games";
import type { RewardAsset } from "@/lib/reward-assets";

export type { WalletSigner } from "@/lib/quest-transactions";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
export const localStreamerSignup = process.env.NEXT_PUBLIC_LOCAL_STREAMER_SIGNUP === "true"
  && (process.env.NEXT_PUBLIC_SOLANA_NETWORK ?? "localnet") === "localnet";

export type CommunityAction = "select" | "mark_refundable" | "accept" | "reject";
export type CommunityQuest = {
  id: string;
  title: string;
  reward_mint?: string | null;
  additional_rules?: string | null;
  status: string;
  vote_count: number;
  total_base_units: string;
  first_funded_at: string | null;
  streamer_wallet: string;
  acceptance_deadline: string | null;
  refund_transition_pending: boolean;
  is_round_winner: boolean;
};
export type CommunityRound = {
  id: string;
  status: "open" | "closed" | "empty";
  started_at: string;
  ends_at: string;
  closed_at: string | null;
  winning_quest_id: string | null;
  total_votes: number;
  my_vote: string | null;
  quests: CommunityQuest[];
};
export type CommunityQuestSummary = Omit<CommunityQuest, "vote_count" | "streamer_wallet" | "is_round_winner"> & {
  funding_deadline: string | null;
  selection_deadline: string | null;
  voting_round_id: string | null;
};
export type CommunityUser = { id: string; wallet: string; role: string };
export type CommunityStream = {
  id: string;
  title: string;
  status: "draft" | "live" | "ended";
  streamer_wallet: string;
  version: number;
  game_slug: GameSlug;
  video_provider: "twitch" | "youtube" | null;
  video_id: string | null;
};
export type CommunityConfig = {
  program_id: string;
  reward_mint: string;
  coordinator_wallet: string | null;
  verifier_wallet: string | null;
};
export type BroadcastDecision = "accepted" | "declined";
export type BroadcastChallengeState = {
  proposals: {
    id: string;
    title: string;
    rules?: string | null;
    suggested_amount_base_units: string | null;
    suggested_reward_asset?: RewardAsset;
    vote_count: number;
  }[];
  reward_asset?: RewardAsset;
  selected_id: string | null;
  decision: BroadcastDecision | null;
  my_vote: string | null;
  my_wallet: string | null;
  accepting: boolean;
};

function envelope<T>(body: { data: T }) {
  return body.data;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    credentials: "include",
    headers: { "content-type": "application/json", ...init?.headers },
  });
  const body = await response.json().catch(() => null) as { data?: T; detail?: string } | null;
  if (!response.ok) throw new Error(typeof body?.detail === "string" ? body.detail : `Community API request failed (${response.status})`);
  return body?.data as T;
}

export function loadStream(streamId: string, signal?: AbortSignal) {
  return request<CommunityStream>(`/streams/${encodeURIComponent(streamId)}`, { signal });
}

export function loadBroadcastChallenges(streamId: string, signal: AbortSignal) {
  return request<BroadcastChallengeState>(`/streams/${encodeURIComponent(streamId)}/community-challenges`, {
    signal, cache: "no-store",
  });
}

export function postBroadcastProposal(
  streamId: string, id: string, title: string, rules: string, suggestedAmount: string | null, rewardAsset: RewardAsset,
) {
  return request<BroadcastChallengeState>(`/streams/${encodeURIComponent(streamId)}/community-challenges`, {
    method: "POST",
    body: JSON.stringify({
      id, title, rules,
      suggested_amount_base_units: suggestedAmount,
      suggested_reward_asset: rewardAsset,
    }),
  });
}

export function voteOnBroadcastProposal(streamId: string, challengeId: string) {
  return request<BroadcastChallengeState>(`/streams/${encodeURIComponent(streamId)}/community-challenges/vote`, {
    method: "POST",
    body: JSON.stringify({ challenge_id: challengeId }),
  });
}

export function finishBroadcastVote(streamId: string) {
  return request<BroadcastChallengeState>(`/streams/${encodeURIComponent(streamId)}/community-challenges/finish`, { method: "POST" });
}

export function decideBroadcastProposal(streamId: string, challengeId: string, decision: BroadcastDecision) {
  return request<BroadcastChallengeState>(`/streams/${encodeURIComponent(streamId)}/community-challenges/decision`, {
    method: "POST",
    body: JSON.stringify({ challenge_id: challengeId, decision }),
  });
}

export function listGameStreams(game: GameSlug, limit: number, offset: number, signal: AbortSignal) {
  const query = new URLSearchParams({ game_slug: game, limit: String(limit), offset: String(offset) });
  return request<{ rooms: CommunityStream[]; has_more: boolean }>(`/streams?${query}`, { signal, cache: "no-store" });
}

export function createBroadcast(game: GameSlug, title: string, url: string) {
  return request<CommunityStream>("/streams", {
    method: "POST",
    body: JSON.stringify({
      game_slug: game,
      title,
      broadcast_url: url,
      activate_streamer: localStreamerSignup,
    }),
  });
}

export function closeBroadcast(streamId: string) {
  return request<CommunityStream>(`/streams/${encodeURIComponent(streamId)}/end`, { method: "POST" });
}

export async function loadCommunity(streamId: string) {
  const [stream, round, quests, config, meResponse] = await Promise.all([
    loadStream(streamId),
    request<CommunityRound | null>(`/streams/${encodeURIComponent(streamId)}/voting-round`),
    request<CommunityQuestSummary[]>(`/streams/${encodeURIComponent(streamId)}/quests`),
    request<CommunityConfig>("/blockchain/config"),
    fetch(`${API_URL}/auth/me`, { credentials: "include" }),
  ]);
  let me: CommunityUser | null = null;
  if (meResponse.ok) {
    me = envelope(await meResponse.json() as { data: CommunityUser });
  }
  return { stream, round, quests, config, me };
}

export async function beginVotingRound(streamId: string, wallet: WalletSigner) {
  await ensureAuthenticated(wallet);
  return request<CommunityRound>(`/streams/${encodeURIComponent(streamId)}/voting-round/start`, {
    method: "POST",
  });
}

export async function voteForQuest(roundId: string, questId: string, wallet: WalletSigner) {
  await ensureAuthenticated(wallet);
  return request<CommunityRound>(`/voting-rounds/${encodeURIComponent(roundId)}/vote`, {
    method: "POST",
    body: JSON.stringify({ quest_id: questId }),
  });
}

export async function closeVotingRound(roundId: string) {
  return request<CommunityRound>(`/voting-rounds/${encodeURIComponent(roundId)}/close`, {
    method: "POST",
  });
}

const ACTION_DISCRIMINATORS: Record<CommunityAction, number[]> = {
  select: [238, 114, 33, 45, 50, 115, 167, 117],
  mark_refundable: [185, 115, 187, 59, 193, 8, 197, 87],
  accept: [227, 152, 182, 25, 142, 11, 231, 72],
  reject: [14, 205, 206, 160, 192, 176, 99, 156],
};

export async function commitCommunityAction(
  action: CommunityAction,
  questId: string,
  wallet: WalletSigner,
  connection: Connection,
  onProgress: (status: string) => void,
) {
  if (!wallet.publicKey) throw new Error("Connect the authorized wallet first.");
  await ensureAuthenticated(wallet);
  const prepared = await request<{
    action: CommunityAction;
    program_id: string;
    config: string;
    quest: string;
    authorized_wallet: string;
  }>(`/quests/${encodeURIComponent(questId)}/actions/prepare`, {
    method: "POST",
    body: JSON.stringify({ action }),
  });
  if (prepared.authorized_wallet !== wallet.publicKey.toBase58()) {
    throw new Error("The connected wallet is not authorized for this action.");
  }
  const actor = wallet.publicKey;
  const accounts = action === "select" || action === "mark_refundable"
    ? [
        { pubkey: new PublicKey(prepared.config), isSigner: false, isWritable: false },
        { pubkey: actor, isSigner: true, isWritable: false },
        { pubkey: new PublicKey(prepared.quest), isSigner: false, isWritable: true },
      ]
    : [
        { pubkey: actor, isSigner: true, isWritable: false },
        { pubkey: new PublicKey(prepared.quest), isSigner: false, isWritable: true },
      ];
  const instruction = new TransactionInstruction({
    programId: new PublicKey(prepared.program_id),
    keys: accounts,
    data: Buffer.from(ACTION_DISCRIMINATORS[action]),
  });
  const latest = await connection.getLatestBlockhash("confirmed");
  const transaction = new Transaction({
    feePayer: actor,
    recentBlockhash: latest.blockhash,
  }).add(instruction);
  onProgress("Waiting for wallet signature");
  const signature: TransactionSignature = await wallet.sendTransaction(transaction, connection);
  onProgress(`Transaction submitted: ${signature}. Waiting for finalized status.`);
  const confirmation = await connection.confirmTransaction({ ...latest, signature }, "finalized");
  if (confirmation.value.err) {
    throw new Error(`Quest action failed on chain: ${JSON.stringify(confirmation.value.err)}`);
  }
  onProgress("Finalized on chain. Reconciling with StreamQuest.");
  for (let attempt = 0; attempt < 15; attempt += 1) {
    const result = await request<{ status: string }>(
      `/quests/${encodeURIComponent(questId)}/actions/reconcile?action=${encodeURIComponent(action)}`,
      { method: "POST", body: JSON.stringify({ signature }) },
    );
    if (result.status === "finalized") return signature;
    await new Promise((resolve) => window.setTimeout(resolve, 1000));
  }
  throw new Error(`Action is finalized on chain but API reconciliation is pending. Signature: ${signature}`);
}

export function communityWebSocketUrl(streamId: string, version: number) {
  const url = new URL(API_URL);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = `${url.pathname.replace(/\/$/, "").replace(/\/api\/v1$/, "")}/ws/streams/${encodeURIComponent(streamId)}`;
  url.searchParams.set("since_version", String(version));
  return url.toString();
}

