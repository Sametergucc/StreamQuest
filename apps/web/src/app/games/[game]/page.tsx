import { notFound } from "next/navigation";
import { GameDirectory } from "@/components/game-directory";
import { GameNav } from "@/components/game-nav";
import { findGame } from "@/lib/games";

type Params = { params: Promise<{ game: string }> };

export async function generateMetadata({ params }: Params) {
  const game = findGame((await params).game);
  return { title: game ? `${game.title} broadcasts · StreamQuest` : "Game not found · StreamQuest" };
}

export default async function GamePage({ params }: Params) {
  const game = findGame((await params).game);
  if (!game) notFound();
  return <main className="game-page"><GameNav /><GameDirectory key={game.slug} game={game} /></main>;
}
