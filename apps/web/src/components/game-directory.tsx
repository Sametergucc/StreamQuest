"use client";

import { useEffect, useState, type CSSProperties, type FormEvent } from "react";
import { useWallet } from "@solana/wallet-adapter-react";
import { WalletMultiButton } from "@solana/wallet-adapter-react-ui";
import { Radio, RotateCw } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TwitchDirectory } from "@/components/twitch-directory";
import { closeBroadcast, createBroadcast, listGameStreams, localStreamerSignup, type CommunityStream } from "@/lib/community";
import { gameArt, type Game } from "@/lib/games";
import { ensureAuthenticated } from "@/lib/quest-transactions";

const pageSize = 12;

export function GameDirectory({ game }: { game: Game }) {
  const discoveryOnly = process.env.NEXT_PUBLIC_DISCOVERY_ONLY === "true";

  return (
    <div className="game-content">
      <section className="game-hero" style={{ "--game-color": game.color } as CSSProperties}>
        <Image src={gameArt(game)} alt="" fill sizes="100vw" priority style={{ objectPosition: game.position }} />
        <div className="game-hero-text">
          <p>{game.genre}</p>
          <h1>{game.title}</h1>
        </div>
      </section>
      <TwitchDirectory game={game.slug} />
      {discoveryOnly ? (
        <section className="game-pane" aria-labelledby="streams-heading">
          <h2 id="streams-heading">StreamQuest rooms</h2>
          <p>Rooms, challenges, and voting are unavailable in this preview.</p>
        </section>
      ) : <GameDirectoryRooms game={game} />}
    </div>
  );
}

function GameDirectoryRooms({ game }: { game: Game }) {
  const wallet = useWallet();
  const router = useRouter();
  const [rooms, setRooms] = useState<CommunityStream[]>([]);
  const [page, setPage] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [actionNotice, setActionNotice] = useState("");
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const roomHref = (id: string) => `/games/${game.slug}/${id}`;

  useEffect(() => {
    const request = new AbortController();
    setLoading(true);
    setLoadError("");
    listGameStreams(game.slug, pageSize, page * pageSize, request.signal)
      .then(({ rooms: result, has_more }) => {
        if (request.signal.aborted) return;
        setRooms(result);
        setHasMore(has_more);
      })
      .catch((error: unknown) => {
        if (!request.signal.aborted) setLoadError(error instanceof Error ? error.message : "Could not load rooms.");
      })
      .finally(() => {
        if (!request.signal.aborted) setLoading(false);
      });
    return () => request.abort();
  }, [game.slug, page, revision]);

  async function publish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setActionError("");
    setActionNotice("");
    setBusy(true);
    try {
      await ensureAuthenticated(wallet);
      const room = await createBroadcast(game.slug, title.trim(), url.trim());
      router.push(roomHref(room.id));
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Could not open the room.");
      setRevision((current) => current + 1);
    } finally {
      setBusy(false);
    }
  }

  async function closeRoom(id: string) {
    if (busy) return;
    setBusy(true);
    setActionError("");
    setActionNotice("");
    try {
      await ensureAuthenticated(wallet);
      await closeBroadcast(id);
      setActionNotice("Broadcast room closed.");
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Could not close the room.");
    } finally {
      setBusy(false);
      setRevision((current) => current + 1);
    }
  }

  return (
    <div className="game-directory">
        <section className="game-pane" aria-labelledby="streams-heading">
          <div className="game-pane-heading">
            <h2 id="streams-heading">StreamQuest rooms</h2>
            <button type="button" className="game-button" disabled={loading} onClick={() => setRevision((current) => current + 1)}>
              <RotateCw size={15} aria-hidden="true" /> Refresh
            </button>
          </div>
          {loading ? <p role="status">Loading broadcasts…</p> : loadError ? (
            <p className="game-error" role="alert">Could not load broadcasts. {loadError}</p>
          ) : rooms.length === 0 ? (
            <p role="status">{page ? "No more rooms on this page." : `No open broadcasts for ${game.shortTitle} yet.`}</p>
          ) : (
            <ul className="game-room-list">
              {rooms.map((room) => (
                <li key={room.id}>
                  <div className="game-room-art"><Image src={gameArt(game)} alt="" fill sizes="92px" /></div>
                  <div className="game-room-title">
                    <strong>{room.title}</strong>
                    <small>{room.video_provider === "twitch" ? "Twitch" : "YouTube"} · {room.streamer_wallet.slice(0, 5)}…{room.streamer_wallet.slice(-4)}</small>
                  </div>
                  <Link className="game-button" href={roomHref(room.id)} aria-label={`Watch ${room.title}`}>Watch</Link>
                  {wallet.publicKey?.toBase58() === room.streamer_wallet && (
                    <button type="button" className="game-button" disabled={busy} onClick={() => void closeRoom(room.id)}
                      aria-label={`Close ${room.title}`}>Close room</button>
                  )}
                </li>
              ))}
            </ul>
          )}
          {(page > 0 || hasMore) && <div className="game-gallery-tools" aria-label="Broadcast pages">
            {page > 0 && <button type="button" className="game-button" disabled={loading}
              onClick={() => setPage((current) => current - 1)} aria-label="Previous page">‹</button>}
            {hasMore && <button type="button" className="game-button" disabled={loading}
              onClick={() => setPage((current) => current + 1)} aria-label="Next page">›</button>}
          </div>}
        </section>
        <section id="broadcast" className="game-pane" aria-labelledby="broadcast-heading">
          <div className="game-pane-heading"><h2 id="broadcast-heading">Open a broadcast room</h2><Radio size={19} aria-hidden="true" /></div>
          <p>Start your video on Twitch or YouTube, then connect your wallet and share the link here.</p>
          {wallet.connected ? (
            <form className="game-form" onSubmit={(event) => void publish(event)}>
              <label>Room title<input value={title} onChange={(event) => setTitle(event.target.value)} required maxLength={120} /></label>
              <label>Broadcast URL<input type="url" value={url} onChange={(event) => setUrl(event.target.value)} required maxLength={512}
                placeholder="https://www.twitch.tv/your_channel" /></label>
              <button type="submit" className="game-button game-button-primary" disabled={busy}>
                {busy ? "Waiting for wallet or server…" : "Open room"}
              </button>
            </form>
          ) : <WalletMultiButton className="game-button game-button-primary" />}
          {actionError && <p className="game-error" role="alert">{actionError}</p>}
          {actionNotice && <p role="status">{actionNotice}</p>}
          {localStreamerSignup && <p>Your first local room enables streaming for this wallet.</p>}
          {game.slug === "gta5" && <p>GTA V rooms also support race quests.</p>}
        </section>
    </div>
  );
}
