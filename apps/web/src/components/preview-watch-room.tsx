"use client";

import { useState } from "react";
import { Link2, Radio } from "lucide-react";
import type { GameSlug } from "@/lib/games";
export function PreviewWatchRoomForm({ game, error }: { game: GameSlug; error?: string }) {
  const errorMessage = error === "title"
    ? "Enter a room title of up to 120 characters."
    : error === "broadcast"
      ? "Enter a Twitch channel URL or a direct YouTube video or live URL."
      : null;

  return (
    <section id="broadcast" className="game-pane" aria-labelledby="broadcast-heading">
      <div className="game-pane-heading">
        <h2 id="broadcast-heading">Open a watch room</h2>
        <Radio size={19} aria-hidden="true" />
      </div>
      <p>Share a Twitch or YouTube broadcast with anyone who has the room link.</p>
      <form className="game-form" action={`/games/${game}/watch/open`} method="post">
        <label>Room title<input name="title" required maxLength={120} aria-invalid={error === "title" || undefined}
          aria-describedby={error === "title" ? "watch-room-error" : undefined} /></label>
        <label>Broadcast URL<input name="broadcast" type="text" inputMode="url" required maxLength={512}
          autoCapitalize="none" spellCheck={false} placeholder="twitch.tv/your_channel"
          aria-invalid={error === "broadcast" || undefined}
          aria-describedby={error === "broadcast" ? "watch-room-error" : undefined} /></label>
        <button type="submit" className="game-button game-button-primary">Open watch room</button>
      </form>
      {errorMessage && <p className="game-error" id="watch-room-error" role="alert">{errorMessage}</p>}
      <p>Preview rooms are shared by link. Voting and rewards are available in the full StreamQuest app.</p>
    </section>
  );
}

export function CopyWatchRoomLink() {
  const [notice, setNotice] = useState("");

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setNotice("Room link copied.");
    } catch {
      setNotice("Copy the room link from your address bar.");
    }
  }

  return (
    <div>
      <button type="button" className="game-button" onClick={() => void copyLink()}>
        <Link2 size={16} aria-hidden="true" /> Copy room link
      </button>
      {notice && <p role="status">{notice}</p>}
    </div>
  );
}
