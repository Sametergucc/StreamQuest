"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronRight, Gem, ShieldCheck, Sparkles, X } from "lucide-react";
import { QuestCreationForm } from "@/components/quest-creation-form";
import type { RewardAsset } from "@/lib/reward-assets";

type QuestModalProps = {
  type: "create" | "contribute";
  streamId: string;
  rewardAsset: RewardAsset;
  onClose: () => void;
  onFunded?: () => void;
};

export function QuestModal({ type, streamId, rewardAsset, onClose, onFunded }: QuestModalProps) {
  const [busy, setBusy] = useState(false);
  const dialogRef = useRef<HTMLElement>(null);
  const busyRef = useRef(busy);
  const onCloseRef = useRef(onClose);
  busyRef.current = busy;
  onCloseRef.current = onClose;

  useEffect(() => {
    const previouslyFocused = document.activeElement;
    const dialog = dialogRef.current;
    const focusableSelector = "button:not(:disabled), input:not(:disabled), textarea:not(:disabled), a[href], [tabindex]:not([tabindex='-1'])";
    const focusables = () => Array.from(dialog?.querySelectorAll<HTMLElement>(focusableSelector) ?? []);
    focusables()[0]?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (document.querySelector(".wallet-adapter-modal")) return;
      if (event.key === "Escape") {
        if (!busyRef.current) {
          event.preventDefault();
          onCloseRef.current();
        }
        return;
      }

      if (event.key !== "Tab") return;
      const elements = focusables();
      if (elements.length === 0) {
        event.preventDefault();
        dialog?.focus();
        return;
      }

      const first = elements[0];
      const last = elements[elements.length - 1];
      if (event.shiftKey && (document.activeElement === first || !dialog?.contains(document.activeElement))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !dialog?.contains(document.activeElement))) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      if (previouslyFocused instanceof HTMLElement && previouslyFocused.isConnected) previouslyFocused.focus();
    };
  }, []);

  return (
    <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget && !busy) onClose(); }}>
      <section className="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title" ref={dialogRef}>
        <button className="modal-close" onClick={() => !busy && onClose()} aria-label="Close"><X size={18}/></button>
        <div className="modal-icon">{type === "create" ? <Sparkles size={19}/> : <Gem size={19}/>}</div>
        <span className="section-kicker">{type === "create" ? "NEW CHALLENGE" : "COMMUNITY REWARD"}</span>
        <h2 id="modal-title">{type === "create" ? "Put a quest in play" : "Back this quest"}</h2>
        {type === "create" ? (
          <>
            <p>Create a RACE_WIN quest and fund its escrow from your connected wallet.</p>
            <QuestCreationForm streamId={streamId} rewardAsset={rewardAsset} onBusyChange={setBusy} onFunded={onFunded} />
          </>
        ) : (
          <>
            <p>The quest cards are design previews and are not connected to funded quest accounts.</p>
            <label>CONTRIBUTION AMOUNT<input placeholder="0.00" inputMode="decimal" disabled/></label>
            <div className="test-token"><ShieldCheck size={15}/> Preview quests have no API quest ID <span>PREVIEW</span></div>
            <button className="modal-submit" disabled>FUNDING UNAVAILABLE FOR PREVIEW QUESTS<ChevronRight size={16}/></button>
            <small className="modal-note">No transaction is sent. Create & fund a real quest from the quest dialog.</small>
          </>
        )}
      </section>
    </div>
  );
}
