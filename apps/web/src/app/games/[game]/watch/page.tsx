import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { BroadcastPlayer } from "@/components/broadcast-player";
import { GameNav } from "@/components/game-nav";
import { CopyWatchRoomLink } from "@/components/preview-watch-room";
import { findGame } from "@/lib/games";
import { watchRoomTitle, watchVideo } from "@/lib/watch-room";

export const metadata: Metadata = {
  title: "Watch room · StreamQuest",
  robots: { index: false, follow: false },
};

type Props = {
  params: Promise<{ game: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export default async function PreviewWatchPage({ params, searchParams }: Props) {
  if (process.env.NEXT_PUBLIC_DISCOVERY_ONLY !== "true") notFound();
  const [{ game: slug }, query] = await Promise.all([params, searchParams]);
  const game = findGame(slug);
  const title = watchRoomTitle(typeof query.title === "string" ? query.title : undefined);
  const video = watchVideo(
    typeof query.provider === "string" ? query.provider : undefined,
    typeof query.video === "string" ? query.video : undefined,
  );
  if (!game || !title || !video) notFound();

  return (
    <main className="game-page game-watch-page">
      <GameNav />
      <div className="game-content">
        <div className="game-watch-heading">
          <div>
            <Link className="game-nav-link" href={`/games/${game.slug}`}>{game.title} broadcasts</Link>
            <h1>{title}</h1>
          </div>
          <CopyWatchRoomLink />
        </div>
        <section className="game-pane game-watch-player" aria-label="Broadcast video">
          <BroadcastPlayer video={{ title, ...video }} />
        </section>
      </div>
    </main>
  );
}
