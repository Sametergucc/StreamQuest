"use client";

import { useState } from "react";
import { useConnection } from "@solana/wallet-adapter-react";
import { PublicKey, Transaction, TransactionInstruction } from "@solana/web3.js";
import { Buffer } from "buffer";
import { ensureAuthenticated, type WalletSigner } from "@/lib/quest-transactions";
import { rewardAssetFromMint, type RewardAsset } from "@/lib/reward-assets";
import { associatedTokenAddress, createAssociatedTokenAccount } from "@/lib/token-instructions";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
type Instruction = {
  program_id: string;
  mint: string;
  token_accounts: { owner: string; address: string }[];
  instruction: { accounts: { pubkey: string; is_signer: boolean; is_writable: boolean }[]; data_base64: string };
};

export function SettlementAction({ questId, status, wallet, rewardAsset }: {
  questId: string; status: string; wallet: WalletSigner | null; rewardAsset: RewardAsset;
}) {
  const { connection } = useConnection();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [signature, setSignature] = useState<string | null>(null);
  const [complete, setComplete] = useState(false);
  const action = status === "verified_success" ? "payout" : "refund";
  if (!["verified_success", "refundable"].includes(status)) return null;

  async function post<T>(suffix: string, body: object): Promise<T> {
    const response = await fetch(`${API_URL}/quests/${encodeURIComponent(questId)}/settlement/${suffix}`, {
      method: "POST", credentials: "include", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
    const data = await response.json() as { data: T; detail?: string };
    if (!response.ok) throw new Error(data.detail || "Settlement request failed.");
    return data.data;
  }
  async function submit() {
    if (!wallet?.publicKey) return;
    setBusy(true);
    setMessage("");
    try {
      await ensureAuthenticated(wallet);
      let submitted = signature;
      if (!submitted) {
        const value = await post<Instruction>("prepare", { action });
        if (rewardAssetFromMint(value.mint) !== rewardAsset) {
          throw new Error("The prepared reward asset does not match this quest.");
        }
        const transaction = new Transaction();
        const mint = new PublicKey(value.mint);
        for (const token of value.token_accounts) {
          const owner = new PublicKey(token.owner);
          if (associatedTokenAddress(owner, mint).toBase58() !== token.address) {
            throw new Error("The prepared destination does not match its associated token account.");
          }
          transaction.add(createAssociatedTokenAccount(wallet.publicKey, owner, mint));
        }
        transaction.add(new TransactionInstruction({
          programId: new PublicKey(value.program_id),
          keys: value.instruction.accounts.map((key) => ({ pubkey: new PublicKey(key.pubkey), isSigner: key.is_signer, isWritable: key.is_writable })),
          data: Buffer.from(value.instruction.data_base64, "base64"),
        }));
        const latest = await connection.getLatestBlockhash("confirmed");
        transaction.feePayer = wallet.publicKey;
        transaction.recentBlockhash = latest.blockhash;
        submitted = await wallet.sendTransaction(transaction, connection);
        setSignature(submitted);
        const result = await connection.confirmTransaction({ ...latest, signature: submitted }, "finalized");
        if (result.value.err) throw new Error("The submitted settlement failed on chain.");
      }
      const result = await post<{ status: string }>("reconcile", { action, signature: submitted });
      setComplete(result.status === "finalized");
      setMessage(result.status === "finalized" ? "Settlement finalized on Solana." : "Awaiting finalized RPC data. Check the same signature again.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Settlement failed.");
    } finally { setBusy(false); }
  }
  return <section className="evidence-panel" aria-label="Quest settlement">
    <p>{action === "payout" ? "Release the verified reward to the streamer's token account." : "Claim the contribution belonging to your connected wallet."}</p>
    {rewardAsset === "SOL" && <p>The receiving wallet can unwrap the settled SOL from its wrapped SOL account.</p>}
    <button className="evidence-submit" disabled={!wallet || busy || complete} onClick={() => void submit()}>
      {busy ? "WAITING…" : complete ? "FINALIZED" : signature ? "CHECK SUBMITTED TRANSACTION" : action === "payout" ? "RELEASE VERIFIED REWARD" : "CLAIM MY REFUND"}
    </button>
    {signature && <code className="evidence-signature">{signature}</code>}
    {message && <p role="status">{message}</p>}
  </section>;
}
