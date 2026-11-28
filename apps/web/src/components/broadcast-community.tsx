"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useWallet } from "@solana/wallet-adapter-react";
import { useWalletModal } from "@solana/wallet-adapter-react-ui";
import { Check, Wallet, X } from "lucide-react";
import { BroadcastChallenges, type VoteFeedback } from "@/components/broadcast-challenges";
import { BroadcastHostPanel } from "@/components/broadcast-host-panel";
import { BroadcastPlayer } from "@/components/broadcast-player";
import {
  decideBroadcastProposal, finishBroadcastVote, loadBroadcastChallenges, postBroadcastProposal,
  voteOnBroadcastProposal, type BroadcastChallengeState, type BroadcastDecision, type CommunityStream,
} from "@/lib/community";
import { ensureAuthenticated } from "@/lib/quest-transactions";
import { formatReward, parseBaseUnits, type RewardAsset } from "@/lib/reward-assets";

export function BroadcastCommunity({ room }: { room: CommunityStream }) {
  const wallet = useWallet();
  const { setVisible } = useWalletModal();
  const [state, setState] = useState<BroadcastChallengeState | null>(null);
  const [title, setTitle] = useState("");
  const [rules, setRules] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState("");
  const [formFeedback, setFormFeedback] = useState<VoteFeedback | null>(null);
  const [voteFeedback, setVoteFeedback] = useState<VoteFeedback | null>(null);
  const [hostFeedback, setHostFeedback] = useState<VoteFeedback | null>(null);
  const [loadError, setLoadError] = useState("");
  const polling = useRef<AbortController | null>(null);
  const mutationPending = useRef(false);
  const lastProposal = useRef<{
    id: string; title: string; rules: string; amount: string | null; asset: RewardAsset;
  } | null>(null);
  const rewardAsset = state?.reward_asset ?? "SQUSD";

  useEffect(() => {
    async function load() {
      if (mutationPending.current) return;
      polling.current?.abort();
      const controller = new AbortController();
      polling.current = controller;
      try {
        const next = await loadBroadcastChallenges(room.id, controller.signal);
        if (!controller.signal.aborted) {
          setState(next);
          setLoadError("");
        }
      } catch (error) {
        if (!controller.signal.aborted) setLoadError(error instanceof Error ? error.message : "Could not load challenges.");
      }
    }
    void load();
    const timer = window.setInterval(() => void load(), 5000);
    return () => {
      window.clearInterval(timer);
      polling.current?.abort();
    };
  }, [room.id]);

  async function submit(
    key: string,
    action: () => Promise<BroadcastChallengeState>,
    feedback: (value: VoteFeedback | null) => void,
    success: string,
  ) {
    if (mutationPending.current) return false;
    if (!wallet.publicKey) {
      setVisible(true);
      return false;
    }
    mutationPending.current = true;
    polling.current?.abort();
    setBusy(key);
    feedback(null);
    try {
      await ensureAuthenticated(wallet);
      setState(await action());
      setLoadError("");
      feedback({ kind: "status", message: success });
      return true;
    } catch (error) {
      feedback({ kind: "alert", message: error instanceof Error ? error.message : "Could not update the challenge." });
      return false;
    } finally {
      mutationPending.current = false;
      setBusy("");
    }
  }

  async function propose(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!wallet.publicKey) {
      setVisible(true);
      return;
    }
    const proposedTitle = title.trim();
    const proposedRules = rules.trim();
    if (!proposedTitle) {
      setFormFeedback({ kind: "alert", message: "Enter a challenge title." });
      return;
    }
    let proposedAmount: string | null = null;
    try {
      if (amount.trim()) proposedAmount = parseBaseUnits(amount, rewardAsset).toString();
    } catch (error) {
      setFormFeedback({ kind: "alert", message: error instanceof Error ? error.message : "Enter a valid amount." });
      return;
    }
    if (lastProposal.current?.title !== proposedTitle || lastProposal.current.rules !== proposedRules ||
        lastProposal.current.amount !== proposedAmount || lastProposal.current.asset !== rewardAsset) {
      lastProposal.current = {
        id: crypto.randomUUID(), title: proposedTitle, rules: proposedRules, amount: proposedAmount, asset: rewardAsset,
      };
    }
    const proposal = lastProposal.current;
    const posted = await submit("proposal", () => postBroadcastProposal(
      room.id, proposal.id, proposal.title, proposal.rules, proposal.amount, proposal.asset,
    ), setFormFeedback, "Challenge proposed. The community can vote on it now.");
    if (posted) {
      lastProposal.current = null;
      setTitle("");
      setRules("");
      setAmount("");
    }
  }

  const proposals = state?.proposals ?? [];
  const accepting = room.status === "live" && state?.accepting === true;
  const votingOpen = accepting && proposals.length > 0;
  const connected = wallet.publicKey !== null;
  const walletAddress = wallet.publicKey?.toBase58();
  const isHost = walletAddress === room.streamer_wallet;
  const pick = proposals.find((item) => item.id === state?.selected_id);
  const decision = state?.decision;
  const decisionLabel = decision === "accepted" ? "Challenge accepted" : decision === "declined" ? "Challenge declined" : null;
  const hostStatus = pick ? `${decisionLabel ?? "Decision pending"} · ${pick.title}`
    : !accepting ? "Voting closed" : proposals.length ? "Community voting" : "Waiting for viewer challenges";
  const entries = proposals.map((item) => ({
    id: item.id,
    title: item.title,
    rules: item.rules,
    reward: item.suggested_amount_base_units
      ? `${formatReward(item.suggested_amount_base_units, item.suggested_reward_asset ?? "SQUSD")} suggested`
      : "Community challenge",
    state: "Proposed",
    votes: item.vote_count,
  }));

  function decide(choice: BroadcastDecision) {
    if (pick) void submit(choice, () => decideBroadcastProposal(room.id, pick.id, choice),
      setHostFeedback, choice === "accepted" ? "Challenge accepted." : "Challenge declined.");
  }

  const hostControls = (
    <BroadcastHostPanel status={hostStatus} feedback={hostFeedback}>
      {accepting && proposals.some((item) => item.vote_count > 0) &&
        <button type="button" className="broadcast-control" disabled={Boolean(busy)} onClick={() =>
          void submit("finish", () => finishBroadcastVote(room.id), setHostFeedback, "Community pick confirmed.")}>
          <Check size={16} aria-hidden="true" /> Close voting
        </button>}
      {pick && !decision && room.status === "live" && <>
        <button type="button" className="broadcast-control broadcast-control-primary" disabled={Boolean(busy)}
          onClick={() => decide("accepted")}><Check size={16} aria-hidden="true" /> Accept challenge</button>
        <button type="button" className="broadcast-control" disabled={Boolean(busy)}
          onClick={() => decide("declined")}><X size={16} aria-hidden="true" /> Decline</button>
      </>}
    </BroadcastHostPanel>
  );

  const composer = !isHost && accepting ? (
    <form className="broadcast-quest-form" onSubmit={(event) => void propose(event)}>
      <label>Challenge name<input placeholder="Suggest a challenge" required maxLength={120} value={title}
        disabled={Boolean(busy)} onChange={(event) => setTitle(event.target.value)} /></label>
      <label>Rules<textarea rows={2} placeholder="Optional rules" maxLength={320} value={rules}
        disabled={Boolean(busy)} onChange={(event) => setRules(event.target.value)} /></label>
      <label>Suggested reward ({rewardAsset})<input inputMode="decimal" placeholder="Optional" maxLength={21}
        value={amount} disabled={Boolean(busy)} onChange={(event) => setAmount(event.target.value)} /></label>
      <small>Suggested rewards are unfunded.</small>
      {connected ? (
        <button type="submit" className="broadcast-control broadcast-control-primary" disabled={Boolean(busy)}>
          {busy === "proposal" ? "Saving…" : "Propose challenge"}
        </button>
      ) : (
        <button type="button" className="broadcast-control broadcast-control-primary" onClick={() => setVisible(true)}>
          <Wallet size={16} aria-hidden="true" /> Connect wallet
        </button>
      )}
      {formFeedback && <p className="broadcast-vote-feedback" role={formFeedback.kind}>{formFeedback.message}</p>}
    </form>
  ) : undefined;

  return <BroadcastPlayer video={room} overlay={
    <BroadcastChallenges entries={entries} selectedId={state?.selected_id ?? null}
      activityLabel={decisionLabel ?? (state?.selected_id ? "Community pick" : votingOpen ? "Voting open"
        : accepting ? `${entries.length} proposed` : !state && room.status === "live" ? "Loading" : "Voting closed")}
      emptyLabel={loadError ? "Challenges are unavailable. Retrying…" : "No challenge proposals yet."}
      votingOpen={votingOpen} walletConnected={connected}
      viewerCanVote={!isHost} hostControls={isHost ? hostControls : undefined} composer={composer}
      myVote={state?.my_wallet === walletAddress ? state?.my_vote ?? null : null}
      busy={busy} feedback={voteFeedback} onConnect={() => setVisible(true)}
      onVote={(id) => void submit(`vote:${id}`, () => voteOnBroadcastProposal(room.id, id),
        setVoteFeedback, "Vote recorded.")}
    />
  } />;
}
