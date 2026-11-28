import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { GameWatch } from "@/components/game-watch";
import { findGame } from "@/lib/games";

export const metadata: Metadata = { title: "Watch broadcast · StreamQuest" };

export default async function WatchPage({ params }: { params: Promise<{ game: string; streamId: string }> }) {
  const { game: slug, streamId } = await params;
  const game = findGame(slug);
  if (!game || !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(streamId)) notFound();
  if (process.env.NEXT_PUBLIC_DISCOVERY_ONLY === "true") redirect(`/games/${game.slug}`);
  return <GameWatch key={streamId} game={game} streamId={streamId} />;
}
