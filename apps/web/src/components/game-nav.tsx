import Link from "next/link";
import { BrandLink } from "@/components/brand-link";

export function GameNav() {
  return (
    <header className="game-nav">
      <BrandLink className="game-brand" />
      <Link href="/enter" className="game-nav-link">All games</Link>
    </header>
  );
}
