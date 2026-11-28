"use client";

import { useEffect, useRef, type ReactNode } from "react";

export function ScrollTimeline({ steps }: { steps: { id: string; content: ReactNode }[] }) {
  const timeline = useRef<HTMLOListElement>(null);

  useEffect(() => {
    const list = timeline.current;
    if (!list) return;
    const rows = Array.from(list.children);
    const markers = Array.from(list.querySelectorAll(".welcome-step-dot"));
    if (markers.length === 0) return;

    const motion = window.matchMedia("(prefers-reduced-motion: no-preference)");
    let frame: number | undefined;

    const update = () => {
      frame = undefined;
      if (!motion.matches) {
        list.removeAttribute("data-scroll-timeline");
        return;
      }

      const centers = markers.map((marker) => {
        const rect = marker.getBoundingClientRect();
        return rect.top + rect.height / 2;
      });
      const first = centers[0];
      const length = Math.max(0, centers[centers.length - 1] - first);
      const viewport = window.innerHeight;
      const remainingScroll = document.documentElement.scrollHeight - viewport - window.scrollY;
      // Let the line reach the last step even if the page ends before it reaches mid-screen.
      const readingPoint = Math.max(viewport * 0.56, viewport - Math.max(0, remainingScroll));
      const progress = Math.max(0, Math.min(length, readingPoint - first));

      list.style.setProperty("--timeline-length", `${length}px`);
      list.style.setProperty("--timeline-progress", String(length === 0 ? 0 : progress / length));
      rows.forEach((row, index) => row.toggleAttribute("data-reached", readingPoint + 1 >= centers[index]));
      list.setAttribute("data-scroll-timeline", "");
    };

    function schedule() {
      if (frame === undefined) frame = window.requestAnimationFrame(update);
    }

    const observer = new ResizeObserver(schedule);
    observer.observe(list);
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    motion.addEventListener("change", schedule);
    schedule();

    return () => {
      observer.disconnect();
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      motion.removeEventListener("change", schedule);
      if (frame !== undefined) window.cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <ol ref={timeline} className="welcome-steps">
      {steps.map(({ id, content }) => (
        <li key={id}>
          <span className="welcome-step-dot" aria-hidden="true" />
          <div className="welcome-step-card">{content}</div>
        </li>
      ))}
    </ol>
  );
}
