"use client";

import { useRef, useState, type CSSProperties } from "react";
import { ArrowDownRight, ArrowLeft, ArrowRight, type LucideIcon } from "lucide-react";

export type OrbitSlide = {
  id: string;
  label: string;
  lead: string;
  title: string;
  icon: LucideIcon;
  accent: string;
  panel: string;
  status: string;
  description: string;
  actionLabel: string;
  action: () => void;
};

export function QuestOrbitCarousel({ slides }: { slides: readonly OrbitSlide[] }) {
  const [index, setIndex] = useState(0);
  const direction = useRef(1);
  const touch = useRef<{ x: number; y: number } | null>(null);
  const slide = slides[index];

  if (!slide) return null;

  const select = (target: number, step?: number) => {
    const next = (target + slides.length) % slides.length;
    if (next === index) return;
    const forward = (next - index + slides.length) % slides.length;
    direction.current = step ?? (forward <= slides.length / 2 ? 1 : -1);
    setIndex(next);
  };

  return (
    <section
      className="quest-orbit"
      aria-label="StreamQuest room guide"
      aria-roledescription="carousel"
      style={{ "--orbit-accent": slide.accent, "--orbit-direction": direction.current } as CSSProperties}
      onKeyDown={(event) => {
        if (event.altKey || event.ctrlKey || event.metaKey) return;
        const targets = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: slides.length - 1 };
        const key = event.key as keyof typeof targets;
        if (!Object.hasOwn(targets, key)) return;
        event.preventDefault();
        select(targets[key], key === "ArrowLeft" ? -1 : key === "ArrowRight" ? 1 : undefined);
      }}
    >
      <div className="orbit-band" aria-hidden="true" />
      <div className="orbit-top">
        <span className="orbit-kicker">StreamQuest <span>/</span> Room guide</span>
        <div className="orbit-controls">
          <button type="button" aria-label="Previous guide card" onClick={() => select(index - 1, -1)} disabled={slides.length < 2}>
            <ArrowLeft size={19} />
          </button>
          <button type="button" aria-label="Next guide card" onClick={() => select(index + 1, 1)} disabled={slides.length < 2}>
            <ArrowRight size={19} />
          </button>
        </div>
      </div>
      <div className="orbit-main">
        <div className="orbit-visual" aria-hidden="true"
          onTouchStart={(event) => {
            const point = event.touches[0];
            touch.current = point ? { x: point.clientX, y: point.clientY } : null;
          }}
          onTouchCancel={() => { touch.current = null; }}
          onTouchEnd={(event) => {
            const start = touch.current;
            touch.current = null;
            const end = event.changedTouches[0];
            if (!start || !end) return;
            const x = end.clientX - start.x;
            if (Math.abs(x) < 45 || Math.abs(x) <= Math.abs(end.clientY - start.y)) return;
            const step = x < 0 ? 1 : -1;
            select(index + step, step);
          }}
        >
          <div className="orbit-disc-swing" key={slide.id}>
            <div className="orbit-disc">
              <div className="orbit-ticks" />
              <div className="orbit-center"><slide.icon strokeWidth={1.35} /></div>
            </div>
          </div>
        </div>
        <div className="orbit-headline" key={`headline:${slide.id}`}>
          <p>{slide.label}</p>
          <h1><span>{slide.lead}</span> <strong>{slide.title}</strong></h1>
        </div>
        <div className="orbit-detail" key={`detail:${slide.id}`}>
          <span className="orbit-detail-icon"><slide.icon aria-hidden="true" size={21} strokeWidth={1.65} /></span>
          <h2>{slide.panel}</h2>
          <p className="orbit-detail-status">{slide.status}</p>
          <p className="orbit-detail-description">{slide.description}</p>
          <button type="button" onClick={slide.action}>{slide.actionLabel}<ArrowDownRight size={17} /></button>
        </div>
      </div>
      <div className="orbit-steps" aria-label="Guide cards">
        {slides.map(({ id, label, icon: Icon, accent }, slideIndex) => (
          <button type="button" key={id} aria-current={slideIndex === index ? "true" : undefined}
            onClick={() => select(slideIndex)} style={{ "--step-accent": accent } as CSSProperties}>
            <span className="orbit-step-icon"><Icon aria-hidden="true" size={18} strokeWidth={1.7} /></span>
            <span>{label}</span>
          </button>
        ))}
      </div>
      <p className="orbit-announcement" aria-live="polite" aria-atomic="true">
        {slide.label}, card {index + 1} of {slides.length}
      </p>
    </section>
  );
}
