import type { Metadata } from "next";
import { GameGallery } from "@/components/game-gallery";
import "../games.css";

export const metadata: Metadata = { title: "Games · StreamQuest" };

export default function EntryPage() {
  return <GameGallery />;
}
