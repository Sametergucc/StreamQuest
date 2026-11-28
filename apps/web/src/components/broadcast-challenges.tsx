"use client";

import { useEffect, useId, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { Check, ChevronDown, ChevronUp, Grip, Maximize2, Plus, Vote, Wallet, X } from "lucide-react";

export type PlayerChallenge = { id: string; title: string; rules?: string | null; reward: string; state: string; votes?: number };
export type VoteFeedback = { kind: "status" | "alert"; message: string };

type BroadcastChallengesProps = {
  entries: PlayerChallenge[];
  selectedId: string | null;
  activityLabel: string;
  emptyLabel: string;
  idleNote?: string;
  votingOpen: boolean;
  viewerCanVote?: boolean;
  hostControls?: ReactNode;
  composer?: ReactNode;
  walletConnected: boolean;
  myVote: string | null;
  busy: string;
  feedback: VoteFeedback | null;
  onConnect: () => void;
  onVote: (id: string) => void;
};

type PanelPosition = { x: number; y: number };
type PanelSize = { width: number; height: number };
type Gesture = {
  pointerId: number;
  bounds: DOMRect;
  panel: DOMRect;
  startX: number;
  startY: number;
};

function fraction(offset: number, available: number, previous: number) {
  return available > 0 ? Math.min(1, Math.max(0, offset / available)) : previous;
}

export function BroadcastChallenges({
  entries, selectedId, activityLabel, emptyLabel, idleNote,
  votingOpen, viewerCanVote = true, hostControls, composer, walletConnected, myVote, busy, feedback, onConnect, onVote,
}: BroadcastChallengesProps) {
  const [expanded, setExpanded] = useState(false);
  const [composing, setComposing] = useState(false);
  const [position, setPosition] = useState<PanelPosition>({ x: 1, y: 0 });
  const [size, setSize] = useState<PanelSize | null>(null);
  const panel = useRef<HTMLElement>(null);
  const form = useRef<HTMLDivElement>(null);
  const gesture = useRef<Gesture | null>(null);
  const panelId = useId();
  const composerId = useId();
  const featured = entries.find((quest) => quest.id === selectedId) ?? entries[0];

  useEffect(() => {
    if (expanded && composing) form.current?.querySelector("input")?.focus();
  }, [expanded, composing]);

  function measure() {
    const element = panel.current;
    if (!element?.parentElement) return null;
    return { bounds: element.parentElement.getBoundingClientRect(), panel: element.getBoundingClientRect() };
  }

  function moveOrResize(mode: "move" | "resize", bounds: DOMRect, rect: DOMRect, dx: number, dy: number) {
    const left = rect.left - bounds.left;
    const top = rect.top - bounds.top;
    if (mode === "move") {
      setPosition((current) => ({
        x: fraction(left + dx, bounds.width - rect.width, current.x),
        y: fraction(top + dy, bounds.height - rect.height, current.y),
      }));
      return;
    }
    const width = Math.min(bounds.width, Math.max(240, rect.width + dx));
    const height = Math.min(bounds.height, Math.max(120, rect.height + dy));
    setSize({ width, height });
    setPosition((current) => ({
      x: fraction(left, bounds.width - width, current.x),
      y: fraction(top, bounds.height - height, current.y),
    }));
  }

  function startGesture(event: PointerEvent<HTMLButtonElement>) {
    if (event.button !== 0 || gesture.current) return;
    const measured = measure();
    if (!measured) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    gesture.current = { ...measured, pointerId: event.pointerId, startX: event.clientX, startY: event.clientY };
  }

  function handleGesture(event: PointerEvent<HTMLButtonElement>, mode: "move" | "resize") {
    const start = gesture.current;
    if (start?.pointerId !== event.pointerId) return;
    moveOrResize(mode, start.bounds, start.panel, event.clientX - start.startX, event.clientY - start.startY);
  }

  function endGesture(event: PointerEvent<HTMLButtonElement>) {
    if (gesture.current?.pointerId === event.pointerId) gesture.current = null;
  }

  function handleArrow(event: KeyboardEvent<HTMLButtonElement>, mode: "move" | "resize") {
    const direction = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    const measured = measure();
    if (!direction || !measured) return;
    event.preventDefault();
    const step = event.shiftKey ? 40 : 12;
    moveOrResize(mode, measured.bounds, measured.panel, direction[0] * step, direction[1] * step);
  }

  const style = {
    "--panel-x": `${position.x * 100}%`,
    "--panel-y": `${position.y * 100}%`,
    "--panel-width": size && `${size.width}px`,
    "--panel-height": size && `${size.height}px`,
  } as CSSProperties;

  return (
    <aside ref={panel} className="broadcast-challenges" data-expanded={expanded} style={style} aria-label="Community challenges">
      <div className="broadcast-challenge-header">
        <button type="button" className="broadcast-panel-button broadcast-panel-grip"
          aria-label="Move challenges panel with arrow keys" title="Drag to move"
          onPointerDown={startGesture} onPointerMove={(event) => handleGesture(event, "move")}
          onLostPointerCapture={endGesture} onKeyDown={(event) => handleArrow(event, "move")}>
          <Grip size={17} aria-hidden="true" />
        </button>
        <button type="button" className="broadcast-challenge-toggle" aria-expanded={expanded}
          aria-controls={panelId} onClick={() => setExpanded((current) => !current)}>
          <strong>Challenges</strong>
          <span className="broadcast-challenge-state" data-voting={votingOpen}>{activityLabel}</span>
          {expanded ? <ChevronUp size={15} aria-hidden="true" /> : <ChevronDown size={15} aria-hidden="true" />}
        </button>
        {composer && <button type="button" className="broadcast-panel-button"
          aria-label={expanded && composing ? "Close challenge form" : "Add challenge"}
          title={expanded && composing ? "Close challenge form" : "Add challenge"}
          aria-expanded={expanded && composing} aria-controls={composerId}
          onClick={() => { setComposing(!(expanded && composing)); setExpanded(true); }}>
          {expanded && composing ? <X size={17} aria-hidden="true" /> : <Plus size={17} aria-hidden="true" />}
        </button>}
      </div>
      {!expanded && featured && <div className="broadcast-challenge-preview">
        <span title={featured.title}>{featured.title}</span>
        <strong>{featured.reward}</strong>
      </div>}
      <div id={panelId} className="broadcast-challenge-body" hidden={!expanded}>
        {entries.length ? (
          <ul className="broadcast-challenge-list">
            {entries.map((quest) => {
              const isMyVote = myVote === quest.id;
              const voteCount = quest.votes;
              return (
                <li key={quest.id} data-selected={isMyVote || selectedId === quest.id}>
                  <strong className="broadcast-challenge-title">{quest.title}</strong>
                  {quest.rules && <p className="broadcast-entry-rules">{quest.rules}</p>}
                  <div className="broadcast-challenge-meta">
                    <span>{quest.reward}</span>
                    <span>{selectedId === quest.id ? "Community pick" : voteCount !== undefined
                      ? `${voteCount} ${voteCount === 1 ? "vote" : "votes"}` : quest.state}</span>
                  </div>
                  {votingOpen && viewerCanVote && walletConnected && <button type="button" className="broadcast-vote"
                    aria-label={isMyVote ? `Your vote for ${quest.title}` : `Vote for ${quest.title}`}
                    aria-pressed={isMyVote} disabled={Boolean(busy) || isMyVote}
                    onClick={() => onVote(quest.id)}>
                    {isMyVote ? <Check size={14} aria-hidden="true" /> : <Vote size={14} aria-hidden="true" />}
                    {busy === `vote:${quest.id}` ? "Saving…" : isMyVote ? "Your vote" : myVote ? "Change vote" : "Vote"}
                  </button>}
                </li>
              );
            })}
          </ul>
        ) : <p>{emptyLabel}</p>}
        {votingOpen && viewerCanVote && !walletConnected && <button type="button" className="broadcast-vote" onClick={onConnect}>
          <Wallet size={14} aria-hidden="true" /> Connect wallet to vote
        </button>}
        {idleNote && <p>{idleNote}</p>}
        {feedback && <p className="broadcast-vote-feedback" role={feedback.kind}>{feedback.message}</p>}
        {hostControls}
        {composer && <div ref={form} id={composerId} className="broadcast-composer" hidden={!composing}>
          {composer}
        </div>}
      </div>
      {expanded && <div className="broadcast-panel-footer">
        <button type="button" className="broadcast-panel-button broadcast-panel-resize"
          aria-label="Resize challenges panel with arrow keys" title="Drag to resize"
          onPointerDown={startGesture} onPointerMove={(event) => handleGesture(event, "resize")}
          onLostPointerCapture={endGesture} onKeyDown={(event) => handleArrow(event, "resize")}>
          <Maximize2 size={14} aria-hidden="true" />
        </button>
      </div>}
    </aside>
  );
}
