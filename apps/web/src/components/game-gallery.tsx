"use client";

import { useRef, useState, type CSSProperties, type PointerEvent } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowLeft, ArrowRight, MoveHorizontal } from "lucide-react";
import { BrandLink } from "@/components/brand-link";
import { KineticGrid } from "@/components/ui/kinetic-grid";
import { gameArt, games } from "@/lib/games";

const columns = games.length / 2;
const modulo = (value: number, count: number) => ((value % count) + count) % count;

export function GameGallery() {
  const [column, setColumn] = useState(0);
  const [dragOffset, setDragOffset] = useState(0);
  const [dragging, setDragging] = useState(false);
  const drag = useRef<{ id: number; origin: number; pitch: number } | null>(null);
  const preventLink = useRef(false);
  const artwork = useRef<HTMLAnchorElement>(null);

  function step(amount: number) {
    setColumn((current) => modulo(current + amount, columns));
  }

  function beginDrag(event: PointerEvent<HTMLDivElement>) {
    if (!event.isPrimary || event.button !== 0 || !artwork.current) return;
    preventLink.current = false;
    drag.current = {
      id: event.pointerId,
      origin: event.clientX,
      pitch: artwork.current.offsetWidth + 22,
    };
  }

  function moveDrag(event: PointerEvent<HTMLDivElement>) {
    const active = drag.current;
    if (!active || event.pointerId !== active.id) return;
    const delta = event.clientX - active.origin;
    if (Math.abs(delta) < 8 && !preventLink.current) return;
    if (!event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.setPointerCapture(event.pointerId);
    }
    preventLink.current = true;
    setDragging(true);
    setDragOffset(delta / active.pitch);
  }

  function finishDrag(event: PointerEvent<HTMLDivElement>) {
    const active = drag.current;
    if (!active || event.pointerId !== active.id) return;
    drag.current = null;
    setDragging(false);
    setDragOffset(0);
    if (event.type !== "pointerup" || !preventLink.current) return;
    const distance = (active.origin - event.clientX) / active.pitch;
    if (Math.abs(distance) >= 0.12) step(Math.sign(distance) * Math.max(1, Math.round(Math.abs(distance))));
  }

  return (
    <main className="game-discovery">
      <KineticGrid />
      <header className="game-nav">
        <BrandLink className="game-brand" />
      </header>
      <div className="game-gallery-heading">
        <div>
          <h1>Choose your game</h1>
          <p>Pick a game to watch a stream or open a room of your own.</p>
        </div>
        <div className="game-gallery-tools">
          <span><MoveHorizontal size={16} aria-hidden="true" /> Drag to explore</span>
          <button type="button" onClick={() => step(-1)} aria-label="Previous games"><ArrowLeft size={20} /></button>
          <button type="button" onClick={() => step(1)} aria-label="Next games"><ArrowRight size={20} /></button>
        </div>
      </div>
      <div
        className="game-wall"
        data-dragging={dragging}
        aria-label="Draggable game artwork"
        onPointerDown={beginDrag}
        onPointerMove={moveDrag}
        onPointerUp={finishDrag}
        onPointerCancel={finishDrag}
        onLostPointerCapture={finishDrag}
        onClickCapture={(event) => {
          if (!preventLink.current || event.detail === 0) return;
          event.preventDefault();
          preventLink.current = false;
        }}
      >
        {games.map((game, index) => {
          const row = Math.floor(index / columns);
          const position = modulo(index % columns - column + dragOffset + columns / 2, columns) - columns / 2;
          return (
            <Link
              key={game.slug}
              ref={index === 0 ? artwork : undefined}
              className="game-tile"
              href={`/games/${game.slug}`}
              tabIndex={-1}
              draggable={false}
              style={{
                "--offset": position,
                "--tilt": `${position * -10}deg`,
                "--rise": `${Math.abs(position) * 10}px`,
                "--row": row,
                "--game-color": game.color,
              } as CSSProperties}
            >
              <div className="game-tile-art">
                <Image src={gameArt(game)} fill sizes="(max-width: 700px) 255px, 410px"
                  alt="" draggable={false} style={{ objectPosition: game.position }} priority={index === 0} />
                <span className="game-tile-action">Browse streams</span>
              </div>
              <div className="game-tile-caption">
                <strong>{game.title}</strong><span>{game.genre}</span>
              </div>
            </Link>
          );
        })}
      </div>
      <nav className="game-index" aria-label="All games">
        {games.map((game) => <Link key={game.slug} href={`/games/${game.slug}`}>{game.shortTitle}</Link>)}
      </nav>
    </main>
  );
}
