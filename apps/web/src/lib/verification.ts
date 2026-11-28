import { Buffer } from "buffer";
import { PublicKey, Transaction, TransactionInstruction, type Connection } from "@solana/web3.js";
import { ensureAuthenticated, type WalletSigner } from "@/lib/quest-transactions";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export type VerificationStatus = {
  id: string;
  status: string;
  additional_rules?: string | null;
  result: {
    status?: string;
    reasons?: string[];
    final_position?: number | null;
    confidence?: number | null;
    confidence_kind?: string;
    decision_source?: string;
  };
  review_deadline: string;
  chain_signature: string | null;
};

export type EvidenceMetadata = {
  id: string;
  content_hash: string;
  content_type: string;
  size_bytes: number;
  duration_seconds: number | null;
  capture_started_at: string;
  capture_ended_at: string;
  created_at: string;
};

async function readResponse<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => null) as { data?: T; detail?: string } | null;
  if (!response.ok) throw new Error(body?.detail || `Verification request failed (${response.status})`);
  return body?.data as T;
}

export async function uploadQuestEvidence(
  questId: string,
  file: File,
  captureStartedAt: Date,
  captureEndedAt: Date,
  wallet: WalletSigner,
) {
  await ensureAuthenticated(wallet);
  const response = await fetch(`${API_URL}/quests/${encodeURIComponent(questId)}/evidence`, {
    method: "POST",
    credentials: "include",
    headers: {
      "content-type": file.type,
      "x-capture-started-at": captureStartedAt.toISOString(),
      "x-capture-ended-at": captureEndedAt.toISOString(),
    },
    body: file,
  });
  return readResponse<{ status: string; verification_job_id: string }>(response);
}

export async function loadQuestVerification(questId: string): Promise<VerificationStatus | null> {
  const response = await fetch(`${API_URL}/quests/${encodeURIComponent(questId)}/verification`, {
    credentials: "include",
  });
  return readResponse<VerificationStatus | null>(response);
}

export async function loadQuestEvidence(questId: string): Promise<EvidenceMetadata[]> {
  const response = await fetch(`${API_URL}/quests/${encodeURIComponent(questId)}/evidence`, {
    credentials: "include",
  });
  return readResponse<EvidenceMetadata[]>(response);
}

export async function loadEvidenceContent(evidenceId: string): Promise<Blob> {
  const response = await fetch(`${API_URL}/evidence/${encodeURIComponent(evidenceId)}/content`, {
    credentials: "include",
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(body?.detail || `Evidence request failed (${response.status})`);
  }
  return response.blob();
}

export async function resolveQuestReview(
  questId: string,
  decision: "SUCCESS" | "FAILURE",
  note: string,
) {
  const response = await fetch(`${API_URL}/quests/${encodeURIComponent(questId)}/verification/review`, {
    method: "POST",
    credentials: "include",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ decision, note }),
  });
  return readResponse<{ status: string; decision: string; review_deadline: string }>(response);
}

export async function submitQuestVerification(
  questId: string,
  wallet: WalletSigner,
  connection: Connection,
  expireAfterReview = false,
) {
  if (!wallet.publicKey) throw new Error("Connect the authorized wallet first.");
  await ensureAuthenticated(wallet);
  const suffix = expireAfterReview ? "/expire" : "";
  const preparedResponse = await fetch(
    `${API_URL}/quests/${encodeURIComponent(questId)}/verification${suffix}/prepare`,
    { method: "POST", credentials: "include" },
  );
  const prepared = await readResponse<{
    program_id: string;
    verifier_wallet?: string;
    instruction: {
      accounts: { pubkey: string; is_signer: boolean; is_writable: boolean }[];
      data_base64: string;
    };
  }>(preparedResponse);
  if (prepared.verifier_wallet && prepared.verifier_wallet !== wallet.publicKey.toBase58()) {
    throw new Error("Connected wallet is not the configured on-chain verifier.");
  }
  const transaction = new Transaction().add(new TransactionInstruction({
    programId: new PublicKey(prepared.program_id),
    keys: prepared.instruction.accounts.map((account) => ({
      pubkey: new PublicKey(account.pubkey),
      isSigner: account.is_signer,
      isWritable: account.is_writable,
    })),
    data: Buffer.from(prepared.instruction.data_base64, "base64"),
  }));
  const latest = await connection.getLatestBlockhash("confirmed");
  transaction.feePayer = wallet.publicKey;
  transaction.recentBlockhash = latest.blockhash;
  const signature = await wallet.sendTransaction(transaction, connection);
  const finalized = await connection.confirmTransaction({ ...latest, signature }, "finalized");
  if (finalized.value.err) {
    throw new Error(`Transaction ${signature} failed on chain: ${JSON.stringify(finalized.value.err)}`);
  }
  const path = expireAfterReview ? "/expire/reconcile" : "/reconcile";
  const reconciledResponse = await fetch(
    `${API_URL}/quests/${encodeURIComponent(questId)}/verification${path}`,
    {
      method: "POST",
      credentials: "include",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ signature }),
    },
  );
  return readResponse<{ status: string; signature: string; quest_status: string }>(reconciledResponse);
}
