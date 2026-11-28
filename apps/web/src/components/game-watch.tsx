"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BroadcastCommunity } from "@/components/broadcast-community";
import { GameNav } from "@/components/game-nav";
import { StreamRoom } from "@/components/stream-room";
import { loadStream, type CommunityStream } from "@/lib/community";
import type { Game } from "@/lib/games";

export function GameWatch({ game, streamId }: { game: Game; streamId: string }) {
  const [room, setRoom] = useState<CommunityStream | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    setError("");
    loadStream(streamId, request.signal)
      .then((result) => {
        if (request.signal.aborted) return;
        if (result.game_slug !== game.slug || !result.video_id) throw new Error("Broadcast room not found for this game.");
        setRoom(result);
      })
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setError(cause instanceof Error ? cause.message : "Could not load the room.");
      });
    return () => request.abort();
  }, [game.slug, streamId, revision]);

  if (room && game.slug === "gta5") return <StreamRoom streamId={room.id} />;

  return (
    <main className="game-page game-watch-page">
      <GameNav />
      <div className="game-content">
        <div className="game-watch-heading">
          <div>
            <Link className="game-nav-link" href={`/games/${game.slug}`}>{game.title} broadcasts</Link>
            <h1>{room?.title ?? "Broadcast room"}</h1>
          </div>
          {room && <button type="button" className="game-button"
            onClick={() => setRevision((current) => current + 1)}>Refresh room</button>}
        </div>
        <section className="game-pane game-watch-player" aria-label="Broadcast video">
          {error ? (
            <><p className="game-error" role="alert">{error}</p>
              <button type="button" className="game-button" onClick={() => setRevision((current) => current + 1)}>Retry</button></>
          ) : room ? <BroadcastCommunity key={room.id} room={room} /> : <p role="status">Loading room…</p>}
        </section>
      </div>
    </main>
  );
}
