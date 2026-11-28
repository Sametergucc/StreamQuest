import { notFound } from "next/navigation";
import { GameDirectory } from "@/components/game-directory";
import { GameNav } from "@/components/game-nav";
import { findGame } from "@/lib/games";

type Params = { params: Promise<{ game: string }> };

export async function generateMetadata({ params }: Params) {
  const game = findGame((await params).game);
  return { title: game ? `${game.title} broadcasts · StreamQuest` : "Game not found · StreamQuest" };
}

export default async function GamePage({ params, searchParams }: Params & {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const game = findGame((await params).game);
  if (!game) notFound();
  const error = process.env.NEXT_PUBLIC_DISCOVERY_ONLY === "true" ? (await searchParams).roomError : undefined;
  return (
    <main className="game-page">
      <GameNav />
      <GameDirectory key={game.slug} game={game} watchRoomError={typeof error === "string" ? error : undefined} />
    </main>
  );
}
