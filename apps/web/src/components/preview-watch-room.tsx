"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Link2, Radio } from "lucide-react";
import type { GameSlug } from "@/lib/games";
import { parseWatchVideo, watchRoomHref, watchRoomTitle } from "@/lib/watch-room";

export function PreviewWatchRoomForm({ game }: { game: GameSlug }) {
  const router = useRouter();
  const [error, setError] = useState("");

  function openRoom(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const title = watchRoomTitle(String(form.get("title") ?? ""));
    const video = parseWatchVideo(String(form.get("broadcast") ?? ""));
    if (!title || !video) {
      setError(title ? "Enter a valid Twitch channel or YouTube video link." : "Enter a room title.");
      return;
    }

    setError("");
    router.push(watchRoomHref(game, title, video.video_provider, video.video_id));
  }

  return (
    <section id="broadcast" className="game-pane" aria-labelledby="broadcast-heading">
      <div className="game-pane-heading">
        <h2 id="broadcast-heading">Open a watch room</h2>
        <Radio size={19} aria-hidden="true" />
      </div>
      <p>Share a Twitch or YouTube broadcast with anyone who has the room link.</p>
      <form className="game-form" onSubmit={openRoom}>
        <label>Room title<input name="title" required maxLength={120} /></label>
        <label>Broadcast URL<input name="broadcast" type="url" required maxLength={512}
          placeholder="https://www.twitch.tv/your_channel" /></label>
        <button type="submit" className="game-button game-button-primary">Open watch room</button>
      </form>
      {error && <p className="game-error" role="alert">{error}</p>}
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
