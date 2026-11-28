"use client";

import { useRef, useState, type FormEvent } from "react";
import { useConnection, useWallet } from "@solana/wallet-adapter-react";
import { useWalletModal } from "@solana/wallet-adapter-react-ui";
import { Check, ChevronRight, ExternalLink, Wallet } from "lucide-react";
import { createAndFundQuest, type QuestProgress } from "@/lib/quest-transactions";
import type { RewardAsset } from "@/lib/reward-assets";

type QuestCreationFormProps = {
  streamId: string;
  rewardAsset: RewardAsset;
  inline?: boolean;
  onBusyChange?: (busy: boolean) => void;
  onFunded?: () => void;
};

export function QuestCreationForm({ streamId, rewardAsset, inline, onBusyChange, onFunded }: QuestCreationFormProps) {
  const { connection } = useConnection();
  const wallet = useWallet();
  const { setVisible } = useWalletModal();
  const [title, setTitle] = useState("");
  const [playerName, setPlayerName] = useState("");
  const [rules, setRules] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<QuestProgress | null>(null);
  const submitted = useRef(false);
  const pending = useRef(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Awaited<ReturnType<typeof createAndFundQuest>> | null>(null);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!wallet.publicKey) {
      setVisible(true);
      return;
    }
    if (pending.current || submitted.current) return;
    if (!title.trim()) {
      setError("Enter a challenge name.");
      return;
    }
    pending.current = true;
    setBusy(true);
    onBusyChange?.(true);
    setError("");
    setProgress({ step: "Preparing wallet sign-in" });
    try {
      const next = await createAndFundQuest(wallet, connection, streamId, title, playerName, amount, rewardAsset, (update) => {
        if (update.signature) submitted.current = true;
        setProgress(update);
      }, rules);
      setResult(next);
      setProgress(null);
      onFunded?.();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Quest transaction failed.");
    } finally {
      pending.current = false;
      setBusy(false);
      onBusyChange?.(false);
    }
  }

  function startAnother() {
    setResult(null);
    setTitle("");
    setRules("");
    setAmount("");
    submitted.current = false;
  }

  const submitClass = inline ? "broadcast-control broadcast-control-primary" : "modal-submit";
  const locked = busy || submitted.current;
  return (
    <form className={inline ? "broadcast-quest-form" : "quest-create-form"} onSubmit={(event) => void create(event)}>
      <label>Challenge name<input placeholder="e.g. Win a street race" required maxLength={120} value={title}
        onChange={(event) => setTitle(event.target.value)} disabled={locked} /></label>
      <label>Rules <textarea rows={2} maxLength={320} value={rules} placeholder="Optional race conditions"
        onChange={(event) => setRules(event.target.value)} disabled={locked} /></label>
      <small>Finish first in a GTA V race. Additional rules require manual review.</small>
      <label>Streamer’s GTA Online name<input placeholder="Optional" value={playerName}
        onChange={(event) => setPlayerName(event.target.value)} disabled={locked} maxLength={32} /></label>
      <label>Reward ({rewardAsset})<input placeholder="0.00" required inputMode="decimal" maxLength={21} value={amount}
        onChange={(event) => setAmount(event.target.value)} disabled={locked} /></label>
      <small>{rewardAsset === "SOL" ? "SOL converts to wrapped SOL for escrow, payout and refunds."
        : "SQUSD test rewards · SOL network fees."} {process.env.NEXT_PUBLIC_SOLANA_NETWORK?.toUpperCase() || "LOCALNET"}</small>
      {result && inline ? (
        <button type="button" className={submitClass} onClick={startAnother}>Create another challenge</button>
      ) : !wallet.publicKey && !locked ? (
        <button type="button" className={submitClass} onClick={() => setVisible(true)}>
          <Wallet size={16} aria-hidden="true" /> Connect wallet
        </button>
      ) : (
        <button type="submit" className={submitClass} disabled={locked || !streamId}>
          {busy ? "Waiting for wallet or network…" : "Create & fund quest"} <ChevronRight size={16} aria-hidden="true" />
        </button>
      )}
      {!streamId && <small>Set up a stream before creating a quest.</small>}
      {progress && <div className="transaction-state" role="status">
        <span>{progress.step}</span>
        {progress.signature && <code>{progress.signature}</code>}
        {progress.explorerUrl && <a href={progress.explorerUrl} target="_blank" rel="noreferrer">View latest transaction <ExternalLink size={12} /></a>}
      </div>}
      {result && <div className="transaction-state success" role="status">
        <span><Check size={13} aria-hidden="true" /> Quest creation and funding finalized.</span>
        <a href={result.createExplorerUrl} target="_blank" rel="noreferrer">View quest creation transaction <ExternalLink size={12} /></a>
        <a href={result.explorerUrl} target="_blank" rel="noreferrer">View funding transaction <ExternalLink size={12} /></a>
      </div>}
      {submitted.current && !busy && !result && <small>Check the submitted signature before attempting another transaction.</small>}
      {error && <p className="transaction-state error" role="alert">{error}</p>}
    </form>
  );
}
