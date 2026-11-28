"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  ExternalLink,
  Gamepad2,
  ListChecks,
  Menu,
  Plus,
  Radio,
  RefreshCw,
  Search,
  Trophy,
  Tv,
  Vote,
  X,
} from "lucide-react";
import { useConnection, useWallet } from "@solana/wallet-adapter-react";
import { useWalletModal } from "@solana/wallet-adapter-react-ui";
import { QuestModal } from "@/components/quest-modal";
import { QuestCreationForm } from "@/components/quest-creation-form";
import { BroadcastPlayer } from "@/components/broadcast-player";
import { BrandLink } from "@/components/brand-link";
import { BroadcastChallenges, type VoteFeedback } from "@/components/broadcast-challenges";
import { BroadcastHostPanel } from "@/components/broadcast-host-panel";
import { formatReward, rewardAssetFromMint } from "@/lib/reward-assets";
import { AdminVerificationReview, EvidenceUpload, VerificationDecision } from "@/components/evidence-upload";
import { SettlementAction } from "@/components/settlement-action";
import { QuestOrbitCarousel, type OrbitSlide } from "@/components/ui/quest-orbit-carousel";
import {
  beginVotingRound,
  closeVotingRound,
  commitCommunityAction,
  communityWebSocketUrl,
  loadCommunity,
  voteForQuest,
  type CommunityAction,
  type CommunityRound,
  type CommunityStream,
  type CommunityUser,
  type CommunityConfig,
  type CommunityQuestSummary,
  type WalletSigner,
} from "@/lib/community";

const WalletControls = dynamic(
  () => import("@/components/wallet-controls").then((module) => module.WalletControls),
  { ssr: false, loading: () => <button className="wallet-button" disabled>Loading wallet…</button> },
);

const menu = [
  { label: "Room overview", icon: Gamepad2, target: "room-overview" },
  { label: "Stream", icon: Tv, target: "live-stream" },
  { label: "Quest queue", icon: ListChecks, target: "quest-queue" },
  { label: "Round result", icon: Trophy, target: "round-result" },
  { label: "Room activity", icon: Activity, target: "room-events" },
];

const questStages = [
  { label: "Funded", status: "funded" },
  { label: "Selected", status: "selected" },
  { label: "Accepted", status: "accepted" },
  { label: "Verified", status: "verified_success" },
];

type RoomEvent = {
  event_id: string;
  version: number;
  type: string;
  quest_id: string | null;
  data: Record<string, unknown>;
  timestamp: string;
};

export function StreamRoom({ streamId }: { streamId: string }) {
  const { connection } = useConnection();
  const wallet = useWallet();
  const { setVisible: setWalletModalVisible } = useWalletModal();
  const publicKey = wallet.publicKey;
  const sendTransaction = wallet.sendTransaction;
  const signMessage = wallet.signMessage;
  const signer = useMemo<WalletSigner | null>(() => {
    if (!publicKey) return null;
    return {
      publicKey,
      signMessage: signMessage ? (message) => signMessage(message) : undefined,
      sendTransaction: (transaction, targetConnection) =>
        sendTransaction(transaction, targetConnection),
    };
  }, [publicKey, signMessage, sendTransaction]);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [modal, setModal] = useState<"create" | "contribute" | null>(null);
  const [voteFeedback, setVoteFeedback] = useState<VoteFeedback | null>(null);
  const [hostFeedback, setHostFeedback] = useState<VoteFeedback | null>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [toast, setToast] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [community, setCommunity] = useState<{
    stream: CommunityStream;
    round: CommunityRound | null;
    quests: CommunityQuestSummary[];
    config: CommunityConfig;
    me: CommunityUser | null;
  } | null>(null);
  const [events, setEvents] = useState<RoomEvent[]>([]);
  const [now, setNow] = useState(Date.now());
  const [currentSection, setCurrentSection] = useState("room-overview");
  const versionRef = useRef(0);
  const closeAttemptRef = useRef("");
  const menuToggleRef = useRef<HTMLButtonElement>(null);
  const searchToggleRef = useRef<HTMLButtonElement>(null);
  const notify = useCallback((message: string) => {
    setToast(message);
    window.setTimeout(() => setToast(""), 3200);
  }, []);

  const refresh = useCallback(async () => {
    const state = await loadCommunity(streamId);
    versionRef.current = Math.max(versionRef.current, state.stream.version);
    setCommunity(state);
    setError("");
    return state;
  }, [streamId]);

  const reloadRoom = useCallback(() => {
    void refresh().catch((cause: unknown) => {
      setError(cause instanceof Error ? cause.message : "Unable to load the room.");
    });
  }, [refresh]);

  useEffect(() => {
    if (!mobileOpen) return;
    const dismiss = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setMobileOpen(false);
      menuToggleRef.current?.focus();
    };
    window.addEventListener("keydown", dismiss);
    return () => window.removeEventListener("keydown", dismiss);
  }, [mobileOpen]);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const state = await refresh();
        if (!active) return;
        setCommunity(state);
      } catch (cause) {
        if (active) setError(cause instanceof Error ? cause.message : "Unable to load the room.");
      }
    };
    void load();
    const poll = window.setInterval(() => void load(), 8000);
    const clock = window.setInterval(() => setNow(Date.now()), 1000);
    return () => {
      active = false;
      window.clearInterval(poll);
      window.clearInterval(clock);
    };
  }, [refresh]);

  useEffect(() => {
    if (!streamId) return;
    let active = true;
    let socket: WebSocket | null = null;
    let reconnectTimer = 0;
    const connect = () => {
      if (!active) return;
      socket = new WebSocket(communityWebSocketUrl(streamId, versionRef.current));
      socket.onmessage = (message) => {
        try {
          const event = JSON.parse(message.data) as RoomEvent;
          versionRef.current = Math.max(versionRef.current, event.version);
          setEvents((current) => [event, ...current].slice(0, 8));
          reloadRoom();
        } catch {
          setError("A room event could not be read. Reloading the room state.");
          reloadRoom();
        }
      };
      socket.onclose = () => {
        if (active) reconnectTimer = window.setTimeout(connect, 1500);
      };
      socket.onerror = () => socket?.close();
    };
    connect();
    return () => {
      active = false;
      window.clearTimeout(reconnectTimer);
      socket?.close();
    };
  }, [reloadRoom, streamId]);

  const round = community?.round ?? null;
  const openRound = round?.status === "open" ? round : null;
  const leftSeconds = openRound
    ? Math.max(0, Math.ceil((new Date(openRound.ends_at).getTime() - now) / 1000))
    : 0;
  const readyQuests = (community?.quests ?? []).filter((quest) => {
    if (quest.status !== "funded" || quest.voting_round_id) return false;
    if (!quest.funding_deadline || !quest.selection_deadline) return false;
    return new Date(quest.funding_deadline).getTime() <= now
      && new Date(quest.selection_deadline).getTime() > now + 60_000;
  });
  const nextFundingDeadline = (community?.quests ?? [])
    .filter((quest) => quest.status === "funded" && quest.funding_deadline)
    .map((quest) => new Date(quest.funding_deadline as string).getTime())
    .filter((deadline) => deadline > now)
    .sort((a, b) => a - b)[0];
  const fundingCloseSeconds = nextFundingDeadline === undefined
    ? null
    : Math.ceil((nextFundingDeadline - now) / 1000);
  const roundQuests = new Map(round?.quests.map((quest) => [quest.id, quest]));
  const displayedQuests = [
    ...(round?.quests ?? []),
    ...(community?.quests ?? []).filter((quest) => !roundQuests.has(quest.id)),
  ];
  const filtered = displayedQuests.filter((quest) =>
    quest.title.toLowerCase().includes(query.toLowerCase()),
  );
  const connectedWallet = wallet.publicKey?.toBase58() ?? null;
  const broadcastRoom = community?.stream.video_id ? community.stream : null;
  const rewardAsset = rewardAssetFromMint(community?.config.reward_mint);
  const broadcastHost = Boolean(connectedWallet && connectedWallet === broadcastRoom?.streamer_wallet);
  const canProposeQuest = !broadcastHost && community?.stream.status !== "ended";
  const isAuthenticatedWallet = Boolean(
    connectedWallet && community?.me?.wallet === connectedWallet,
  );
  const coordinator = Boolean(
    connectedWallet && community?.config.coordinator_wallet === connectedWallet,
  );
  const canManageRound = Boolean(
    connectedWallet
      && (connectedWallet === community?.stream.streamer_wallet || coordinator),
  );
  const winner = round?.quests.find((quest) => quest.id === round.winning_quest_id) ?? null;
  const winnerStage = winner?.status === "paid"
    ? questStages.length
    : questStages.findIndex(({ status }) => status === winner?.status);
  const selectedQuest = (round?.quests ?? []).find((quest) => quest.status === "selected") ?? null;
  const acceptanceSeconds = selectedQuest?.acceptance_deadline
    ? Math.max(0, Math.ceil((new Date(selectedQuest.acceptance_deadline).getTime() - now) / 1000))
    : null;
  const canStartRound = !openRound && readyQuests.length > 0
    && !["funded", "selected", "accepted", "verified_success"].includes(winner?.status ?? "");

  useEffect(() => {
    if (!openRound || leftSeconds > 0 || closeAttemptRef.current === openRound.id) return;
    closeAttemptRef.current = openRound.id;
    void closeVotingRound(openRound.id)
      .then(() => refresh())
      .catch((cause) => {
        closeAttemptRef.current = "";
        setError(cause instanceof Error ? cause.message : "Could not close the round.");
      });
  }, [leftSeconds, openRound, refresh]);

  const handleStartRound = async () => {
    if (busy) return;
    if (!signer) return notify("Connect and authenticate a wallet to start the round.");
    setBusy("start");
    setHostFeedback(null);
    try {
      await beginVotingRound(streamId, signer);
      await refresh();
      setHostFeedback({ kind: "status", message: "Voting opened." });
      notify("The 60-second voting round is open.");
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Could not start the voting round.";
      setError(message);
      setHostFeedback({ kind: "alert", message });
    } finally {
      setBusy("");
    }
  };

  const handleVote = async (questId: string, fromPlayer = false) => {
    if (busy || broadcastHost || !openRound || leftSeconds === 0) return;
    if (!signer) {
      setWalletModalVisible(true);
      return;
    }
    const roundId = openRound.id;
    setBusy(`vote:${questId}`);
    setVoteFeedback(null);
    try {
      await voteForQuest(roundId, questId, signer);
      const message = "Vote recorded.";
      setVoteFeedback({ kind: "status", message });
      if (!fromPlayer) notify(message);
      reloadRoom();
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Could not record the vote.";
      setVoteFeedback({ kind: "alert", message });
      if (!fromPlayer) setError(message);
    } finally {
      setBusy("");
    }
  };

  const handleChainAction = async (action: CommunityAction, questId: string) => {
    if (busy) return;
    if (!signer) return notify("Connect the authorized wallet first.");
    const isDecision = action === "accept" || action === "reject";
    setBusy(`action:${questId}:${action}`);
    setError("");
    if (isDecision) setHostFeedback(null);
    try {
      await commitCommunityAction(action, questId, signer, connection, (status) => setToast(status));
      await refresh();
      if (isDecision) {
        setHostFeedback({ kind: "status", message: action === "accept" ? "Challenge accepted." : "Challenge declined." });
      }
      notify("The finalized quest action was reconciled.");
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Quest action failed.";
      setError(message);
      if (isDecision) setHostFeedback({ kind: "alert", message });
    } finally {
      setBusy("");
    }
  };

  const formatCountdown = (seconds: number) =>
    `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;

  function goTo(target: string) {
    setCurrentSection(target);
    setMobileOpen(false);
    const section = document.getElementById(target);
    section?.focus({ preventScroll: true });
    section?.scrollIntoView({ block: "start" });
  }

  function closeSearch() {
    setSearchOpen(false);
    setQuery("");
    searchToggleRef.current?.focus();
  }

  async function shareRoom() {
    try {
      await navigator.clipboard.writeText(new URL(location.pathname, location.origin).href);
      notify("Room link copied.");
    } catch {
      notify("Copy the room link from your browser’s address bar.");
    }
  }

  const slides: OrbitSlide[] = [
    {
      id: "stream", label: "Stream", lead: "Back the", title: "Challenge",
      icon: Gamepad2, accent: "#f5f5f9", panel: "Stream room",
      status: community?.stream.status ?? "Loading room",
      description: community?.stream.title ?? "Watch the creator and follow the room’s challenges.",
      actionLabel: "View stream", action: () => goTo("live-stream"),
    },
    {
      id: "challenge", label: "Challenge", lead: "Set the", title: "Quest",
      icon: ListChecks, accent: "#ebebf2", panel: broadcastHost ? "Viewer quests" : "Create a quest",
      status: "GTA V · Race win", description: broadcastHost ? "Review challenges proposed by your viewers."
        : `Propose a race challenge and lock a reward in ${rewardAsset}.`,
      actionLabel: canProposeQuest ? broadcastRoom ? "Open stream" : "Create quest" : "View quests",
      action: () => canProposeQuest && !broadcastRoom ? setModal("create") : goTo(canProposeQuest ? "live-stream" : "quest-queue"),
    },
    {
      id: "vote", label: "Vote", lead: "Pick the", title: "Next move",
      icon: Vote, accent: "#dedee7", panel: "Community vote",
      status: openRound ? `${formatCountdown(leftSeconds)} remaining` : round?.status === "closed" ? "Round closed" : "Voting closed",
      description: "Each connected wallet can cast one vote and change it before the round closes.",
      actionLabel: "View quests", action: () => goTo("quest-queue"),
    },
    {
      id: "result", label: "Result", lead: "See the", title: "Outcome",
      icon: Trophy, accent: "#efeff4", panel: "Round result",
      status: winner ? winner.status.replaceAll("_", " ") : "No winner yet",
      description: winner?.title ?? "Follow acceptance, evidence verification, and the final payout or refunds.",
      actionLabel: "View result", action: () => goTo("round-result"),
    },
  ];

  const playerVotingOpen = Boolean(openRound && leftSeconds > 0);
  const playerChallenges = (playerVotingOpen && openRound ? openRound.quests : displayedQuests).map((quest) => ({
    id: quest.id,
    title: quest.title,
    rules: quest.additional_rules,
    reward: formatReward(quest.total_base_units, rewardAssetFromMint(quest.reward_mint)),
    state: quest.status.replaceAll("_", " "),
    votes: roundQuests.get(quest.id)?.vote_count,
  }));
  const raceDecision = selectedQuest?.streamer_wallet === connectedWallet ? selectedQuest : null;
  const raceHostStatus = raceDecision ? `Decision pending · ${raceDecision.title}`
    : playerVotingOpen ? `Voting open · ${formatCountdown(leftSeconds)}`
    : winner?.status === "funded" ? "Waiting for the coordinator"
    : canStartRound ? "Viewer challenges are ready for voting"
    : winner?.status === "accepted" ? `Challenge accepted · ${winner.title}`
    : "Waiting for viewer challenges";
  const hostControls = (
    <BroadcastHostPanel status={raceHostStatus} feedback={hostFeedback}>
      {canStartRound && <button type="button" className="broadcast-control broadcast-control-primary"
        disabled={Boolean(busy)} onClick={() => void handleStartRound()}>Start voting</button>}
      {raceDecision && <>
        <button type="button" className="broadcast-control broadcast-control-primary"
          disabled={Boolean(busy) || acceptanceSeconds === 0}
          onClick={() => void handleChainAction("accept", raceDecision.id)}>Accept challenge</button>
        <button type="button" className="broadcast-control" disabled={Boolean(busy) || acceptanceSeconds === 0}
          onClick={() => void handleChainAction("reject", raceDecision.id)}>Decline</button>
      </>}
    </BroadcastHostPanel>
  );
  const streamPanel = (
    <section id="live-stream" className={`sq-panel sq-anchor sq-stream${broadcastRoom ? " sq-stream-featured" : ""}`}
      tabIndex={-1} aria-labelledby="stream-heading">
      <div className="sq-panel-head">
        <div><div className="sq-kicker">GTA V · RACE WIN</div><h2 id="stream-heading">Stream</h2></div>
        <button type="button" className="sq-icon-button" aria-label="Copy stream room link"
          onClick={() => void shareRoom()}><ExternalLink size={17} /></button>
      </div>
      {broadcastRoom ? (
        <BroadcastPlayer video={broadcastRoom} overlay={
            <BroadcastChallenges entries={playerChallenges} selectedId={round?.winning_quest_id ?? null}
              activityLabel={playerVotingOpen ? `Vote · ${formatCountdown(leftSeconds)}`
                : winner ? "Round result" : `${playerChallenges.length} queued`}
              emptyLabel="No funded challenges yet."
              idleNote={!playerVotingOpen && playerChallenges.length > 0 && !winner
                ? "Voting opens when the host starts a round." : undefined}
              votingOpen={playerVotingOpen}
              viewerCanVote={!broadcastHost} hostControls={broadcastHost ? hostControls : undefined}
              composer={canProposeQuest && <QuestCreationForm streamId={streamId} rewardAsset={rewardAsset} inline onFunded={reloadRoom} />}
              walletConnected={Boolean(signer)} myVote={isAuthenticatedWallet ? openRound?.my_vote ?? null : null}
              busy={busy} feedback={voteFeedback} onVote={(id) => void handleVote(id, true)}
              onConnect={() => setWalletModalVisible(true)} />
          }
        />
      ) : (
        <div className="sq-player">
          <span className="sq-player-state">{community?.stream.status ?? "Loading room"}</span>
          <Tv size={31} aria-hidden="true" strokeWidth={1.4} />
          <strong>Video unavailable</strong>
          <p>The creator hasn’t connected a video source.</p>
        </div>
      )}
      <div className="sq-stream-meta">
        <span>{community?.stream.title ?? "Stream room"}</span>
        <button type="button" className="sq-text-button" onClick={reloadRoom}><RefreshCw size={14} /> Refresh</button>
      </div>
    </section>
  );

  return (
    <main className="sq-shell">
      <aside id="room-navigation" className={`sq-sidebar ${collapsed ? "sq-slim" : ""} ${mobileOpen ? "sq-mobile-open" : ""}`}>
        <div className="sq-brand-row">
          <BrandLink className="sq-brand" />
          <button type="button" className="sq-icon-button sq-collapse" onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}>
            {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
          </button>
        </div>
        <nav className="sq-nav" aria-label="Room navigation">
          <Link href={community?.stream.video_id ? "/games/gta5" : "/enter"}
            aria-label={community?.stream.video_id ? "GTA V broadcasts" : "All games"}>
            <Gamepad2 size={18} aria-hidden="true" /><span>{community?.stream.video_id ? "GTA V broadcasts" : "All games"}</span>
          </Link>
          {menu.map(({ label, icon: Icon, target }) => (
            <a key={target} href={`#${target}`} aria-label={label} title={collapsed ? label : undefined}
              aria-current={currentSection === target ? "location" : undefined}
              onClick={(event) => { event.preventDefault(); goTo(target); }}>
              <Icon size={18} aria-hidden="true" /><span>{label}</span>
            </a>
          ))}
        </nav>
        <div className="sq-sidebar-account">
          <span className="sq-account-icon" aria-hidden="true">{connectedWallet?.[0] ?? "S"}</span>
          <div>
            <strong>{connectedWallet ? `${connectedWallet.slice(0, 4)}…${connectedWallet.slice(-4)}` : "Guest viewer"}</strong>
            <span>{isAuthenticatedWallet ? "Signed in" : connectedWallet ? "Wallet connected" : "Connect to participate"}</span>
          </div>
        </div>
      </aside>
      {mobileOpen && <button type="button" className="sq-scrim" aria-label="Close navigation" onClick={() => {
        setMobileOpen(false);
        menuToggleRef.current?.focus();
      }} />}
      <div className="sq-workspace">
        <header className="sq-topbar">
          <div className="sq-room-identity">
            <button type="button" className="sq-icon-button sq-menu-toggle" ref={menuToggleRef}
              aria-label={mobileOpen ? "Close navigation" : "Open navigation"} aria-controls="room-navigation"
              aria-expanded={mobileOpen} onClick={() => setMobileOpen(!mobileOpen)}><Menu size={20} /></button>
            <span className="sq-room-glyph"><Radio size={17} aria-hidden="true" /></span>
            <div><span>Stream room</span><strong>{community?.stream.title ?? "StreamQuest"}</strong></div>
          </div>
          <div className="top-actions sq-top-actions">
            <span className="sq-network"><i aria-hidden="true" />{process.env.NEXT_PUBLIC_SOLANA_NETWORK?.toUpperCase() || "LOCALNET"}</span>
            <button type="button" className="sq-icon-button" ref={searchToggleRef} onClick={() => searchOpen ? closeSearch() : setSearchOpen(true)}
              aria-label="Search quests" aria-expanded={searchOpen} aria-controls={searchOpen ? "quest-search" : undefined}><Search size={19} /></button>
            <WalletControls onNotice={notify} />
          </div>
          {searchOpen && (
            <form id="quest-search" className="sq-search" role="search" aria-label="Quest search"
              onSubmit={(event) => { event.preventDefault(); goTo("quest-queue"); }}
              onKeyDown={(event) => { if (event.key === "Escape") closeSearch(); }}>
              <Search size={19} aria-hidden="true" />
              <input autoFocus type="search" aria-label="Search quest titles" placeholder="Search quest titles" value={query} onChange={(event) => setQuery(event.target.value)} />
              <button type="submit" className="sq-search-submit">View results</button>
              <button type="button" className="sq-icon-button" onClick={closeSearch} aria-label="Close search"><X size={18} /></button>
            </form>
          )}
        </header>

        <div className="sq-content">
          {error && <div className="sq-error" role="status"><span>{error}</span><button type="button" onClick={reloadRoom}>Retry</button></div>}
          {broadcastRoom && streamPanel}
          <div id="room-overview" className="sq-anchor" tabIndex={-1}><QuestOrbitCarousel slides={slides} /></div>

          <div className={`sq-room-grid${broadcastRoom ? " sq-room-grid-with-video" : ""}`}>
            {!broadcastRoom && streamPanel}

            <aside id="quest-queue" className="sq-panel sq-anchor sq-queue" tabIndex={-1} aria-labelledby="queue-heading">
              <div className="sq-panel-head">
                <div><div className="sq-kicker">COMMUNITY PICKS</div><h2 id="queue-heading">Quest queue <span className="sq-count">{displayedQuests.length}</span></h2></div>
                {canProposeQuest && !broadcastRoom && <button type="button" className="sq-primary-button" onClick={() => setModal("create")}><Plus size={17} /> Create quest</button>}
              </div>
              <div className="sq-round">
                <div><strong>{openRound ? "Voting open" : round?.status === "closed" ? "Round closed" : "Funding window"}</strong>
                  <span>{openRound ? formatCountdown(leftSeconds) : `${readyQuests.length} eligible`}</span></div>
                <div className="sq-meter" aria-hidden="true"><i style={{ width: openRound ? `${Math.min(100, leftSeconds / 60 * 100)}%` : "0%" }} /></div>
              </div>
              <div className="sq-vote-total">
                <span>Total votes <strong>{round ? round.total_votes : community ? 0 : "—"}</strong></span>
                {openRound && <span>One vote per wallet</span>}
              </div>
              {query && <div className="sq-filter">
                <span>Results for “{query}”</span><button type="button" className="sq-text-button" onClick={() => setQuery("")}>Clear</button>
              </div>}
              <div className="sq-quests">
                {filtered.length === 0 ? (
                  <p className="sq-empty">{!community ? "Waiting for room data." : query ? "No quests match your search." : "No quests in this room yet."}</p>
                ) : filtered.map((quest) => {
                  const roundQuest = roundQuests.get(quest.id);
                  const isMyVote = isAuthenticatedWallet && openRound?.my_vote === quest.id;
                  const isWinner = quest.id === round?.winning_quest_id;
                  const progress = roundQuest && round?.total_votes ? Math.round((roundQuest.vote_count / round.total_votes) * 100) : 0;
                  return (
                    <article className="sq-quest" key={quest.id}>
                      <div className="sq-quest-status"><span>{isWinner ? "Round winner" : quest.status.replaceAll("_", " ")}</span>
                        <strong>{formatReward(quest.total_base_units, rewardAssetFromMint(quest.reward_mint))}</strong></div>
                      <h3>{quest.title}</h3>
                      {quest.additional_rules && <p>{quest.additional_rules}</p>}
                      {roundQuest && <div className="sq-quest-votes">
                        <span>{roundQuest.vote_count} votes <b>{progress}%</b></span>
                        <div className="sq-meter" aria-hidden="true"><i style={{ width: `${progress}%` }} /></div>
                      </div>}
                      {!broadcastHost && openRound && roundQuest && (
                        <button type="button" className="sq-secondary-button" aria-pressed={isMyVote}
                          disabled={Boolean(busy) || leftSeconds === 0} onClick={() => void handleVote(quest.id)}>
                          {isMyVote ? <Check size={15} /> : <Vote size={15} />}
                          {busy === `vote:${quest.id}` ? "Saving…" : isMyVote ? "Your vote"
                            : isAuthenticatedWallet && openRound.my_vote ? "Change vote" : "Vote"}
                        </button>
                      )}
                      {quest.refund_transition_pending && coordinator && quest.status === "funded" && (
                        <button type="button" disabled={Boolean(busy)} className="sq-secondary-button sq-danger" onClick={() => void handleChainAction("mark_refundable", quest.id)}>
                          {busy === `action:${quest.id}:mark_refundable` ? "Waiting…" : "Mark refundable on Solana"}
                        </button>
                      )}
                      {!isWinner && <SettlementAction key={`${quest.id}:${connectedWallet}`} questId={quest.id} status={quest.status}
                        rewardAsset={rewardAssetFromMint(quest.reward_mint)} wallet={signer} />}
                    </article>
                  );
                })}
              </div>
              {!broadcastHost && canStartRound && <button type="button" className="sq-secondary-button" disabled={Boolean(busy) || !canManageRound}
                onClick={() => void handleStartRound()}>{busy === "start" ? "Opening round…" : canManageRound ? "Start 60-second round" : "Streamer starts the round"}</button>}
              {!openRound && readyQuests.length === 0 && fundingCloseSeconds !== null && (
                <p className="sq-funding-note">Funding closes in {formatCountdown(fundingCloseSeconds)}. Eligible quests can then enter the next round.</p>
              )}
              <div className="sq-queue-foot"><CircleHelp aria-hidden="true" size={15} /><span>Ties go to the higher reward, then earliest funding and quest ID.</span></div>
            </aside>

            <section id="round-result" className="sq-panel sq-anchor sq-result" tabIndex={-1} aria-labelledby="result-heading">
              <div className="sq-panel-head">
                <div><div className="sq-kicker">COMMUNITY VOTE</div><h2 id="result-heading">Round result</h2></div>
                <span className="sq-panel-icon"><Trophy size={19} aria-hidden="true" /></span>
              </div>
              <div className="sq-result-body">
                <div><span className="sq-result-state">{winner?.status.replaceAll("_", " ") ?? "No winner yet"}</span>
                  <h3>{winner?.title ?? "The next quest is up to the community"}</h3>
                  <p>{winner?.status === "funded" ? "The coordinator must confirm the winner on Solana." : !winner ? "The round winner appears here after voting closes." : null}</p>
                </div>
                {winner && <div className="sq-result-reward"><span>Reward</span><strong>{formatReward(winner.total_base_units, rewardAssetFromMint(winner.reward_mint))}</strong></div>}
              </div>
              {winnerStage >= 0 && <ol className="sq-quest-stages" aria-label="Quest progress">
                {questStages.map(({ label }, index) => (
                  <li key={label} aria-current={index === winnerStage ? "step" : undefined} data-reached={index <= winnerStage}>
                    {index < winnerStage && <Check size={13} aria-hidden="true" />}{label}
                  </li>
                ))}
              </ol>}
              {winner?.status === "funded" && coordinator && <div className="sq-decisions">
                <span>Coordinator signature required.</span>
                <button type="button" className="sq-secondary-button" disabled={Boolean(busy)} onClick={() => void handleChainAction("select", winner.id)}>
                  {busy === `action:${winner.id}:select` ? "Waiting…" : "Select on Solana"}
                </button>
              </div>}
              {!broadcastHost && selectedQuest && selectedQuest.streamer_wallet === connectedWallet && <div className="sq-decisions">
                <span>Streamer decision closes in {acceptanceSeconds === null ? "—" : formatCountdown(acceptanceSeconds)}.</span>
                <button type="button" className="sq-secondary-button" disabled={Boolean(busy)} onClick={() => void handleChainAction("accept", selectedQuest.id)}>Accept</button>
                <button type="button" className="sq-secondary-button sq-danger" disabled={Boolean(busy)} onClick={() => void handleChainAction("reject", selectedQuest.id)}>Reject</button>
              </div>}
              {winner?.status === "accepted" && winner.streamer_wallet === connectedWallet && <EvidenceUpload questId={winner.id} wallet={signer} />}
              {winner?.status === "accepted" && community?.me?.role === "admin" && <AdminVerificationReview questId={winner.id} />}
              {winner?.status === "accepted" && community?.config.verifier_wallet === connectedWallet && <VerificationDecision questId={winner.id} wallet={signer} />}
              {winner && <SettlementAction key={`${winner.id}:${connectedWallet}`} questId={winner.id} status={winner.status}
                rewardAsset={rewardAssetFromMint(winner.reward_mint)} wallet={signer} />}
            </section>

            <section id="room-events" className="sq-panel sq-anchor sq-events" tabIndex={-1} aria-labelledby="events-heading">
              <div className="sq-panel-head"><h2 id="events-heading">Room activity</h2>
                <button type="button" className="sq-text-button" onClick={reloadRoom}><RefreshCw size={14} /> Refresh</button>
              </div>
              {events.length === 0 ? <p className="sq-empty">Funding, votes, and quest updates will appear here.</p> : (
                <ul className="sq-event-list">
                  {events.map((event) => <li key={event.event_id}><Activity size={16} aria-hidden="true" />
                    <strong>{event.type.replaceAll(".", " ").replaceAll("_", " ")}</strong>
                    <span>{event.quest_id ? `Quest ${event.quest_id.slice(0, 8)}` : "Room update"}</span>
                    <time dateTime={event.timestamp}>{new Date(event.timestamp).toLocaleTimeString()}</time>
                  </li>)}
                </ul>
              )}
            </section>
          </div>
          <footer className="sq-footer">
            <span>{error ? "Room connection interrupted" : community ? "Room connected" : "Connecting to room"}</span>
            <span>{rewardAsset === "SOL" ? "Rewards settle as wrapped SOL." : "On-chain rewards use SQUSD test tokens. Network fees use SOL."}</span>
          </footer>
        </div>
      </div>
      {modal && !broadcastHost && <QuestModal type={modal} streamId={streamId} rewardAsset={rewardAsset}
        onClose={() => setModal(null)} onFunded={reloadRoom} />}
      {toast && <div className="toast" role="status"><ArrowUpRight size={15} aria-hidden="true" />{toast}</div>}
    </main>
  );
}
