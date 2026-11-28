"use client";

import { useEffect, useRef } from "react";

type Point = { x: number; y: number };
type GridNode = Point & { glow: number };
type Ripple = Point & { started: number };

const cellSize = 55;
const influenceRadius = 260;
const rippleLife = 830;
const mix = (start: number, end: number, weight: number) => start + (end - start) * weight;
const ease = (weight: number) => weight * weight * (3 - 2 * weight);

function highlight(opacity: number) {
  return `rgba(74, 158, 255, ${opacity})`;
}

function gridColor(glow: number, idleOpacity: number, activeOpacity: number) {
  const red = Math.round(mix(255, 74, glow));
  const green = Math.round(mix(255, 158, glow));
  return `rgba(${red}, ${green}, 255, ${mix(idleOpacity, activeOpacity, glow)})`;
}

function drawLine(context: CanvasRenderingContext2D, from: GridNode, to: GridNode) {
  const glow = (from.glow + to.glow) / 2;
  context.strokeStyle = gridColor(glow, .13, .86);
  context.lineWidth = mix(.8, 1.5, glow);
  context.beginPath();
  context.moveTo(from.x, from.y);
  context.lineTo(to.x, to.y);
  context.stroke();
}

function gridNode(
  x: number,
  y: number,
  pin: number,
  cursor: Point | null,
  intensity: number,
  ripples: Ripple[],
  now: number,
): GridNode {
  let offsetX = 0;
  let offsetY = 0;
  let glow = 0;
  if (cursor && pin > 0) {
    const dx = x - cursor.x;
    const dy = y - cursor.y;
    const distance = Math.hypot(dx, dy);
    glow = Math.max(0, 1 - distance / influenceRadius) * pin * intensity;
    if (distance > 0 && glow > 0) {
      const pull = ease(glow) * 24 * Math.min(1, distance / 60) / distance;
      offsetX -= dx * pull;
      offsetY -= dy * pull;
    }
  }

  for (const ripple of ripples) {
    const dx = x - ripple.x;
    const dy = y - ripple.y;
    const distance = Math.hypot(dx, dy);
    const age = Math.max(0, now - ripple.started);
    const waveDistance = distance - age * .4;
    if (distance === 0 || Math.abs(waveDistance) >= cellSize) continue;
    const push = (1 - Math.abs(waveDistance) / cellSize) * (1 - age / rippleLife) * 18 * pin;
    offsetX -= dx / distance * push * Math.sign(waveDistance);
    offsetY -= dy / distance * push * Math.sign(waveDistance);
  }
  return { x: x + offsetX, y: y + offsetY, glow: ease(glow) };
}

export function KineticGrid() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const host = canvas?.parentElement;
    const context = canvas?.getContext("2d");
    if (!canvas || !host || !context) return;

    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let width = 0;
    let height = 0;
    let target: Point | null = null;
    let cursor: Point | null = null;
    let intensity = 0;
    let ripples: Ripple[] = [];
    let frame: number | null = null;

    function queueFrame() {
      if (frame === null && !motion.matches) frame = window.requestAnimationFrame(draw);
    }

    function draw(now: number) {
      frame = null;
      if (!context || !width || !height || motion.matches) return;
      const goal = target ? 1 : 0;
      intensity = mix(intensity, goal, .14);
      if (Math.abs(intensity - goal) < .01) intensity = goal;
      if (target) {
        cursor = cursor
          ? { x: mix(cursor.x, target.x, .16), y: mix(cursor.y, target.y, .16) }
          : target;
      }
      ripples = ripples.filter(({ started }) => now - started < rippleLife);

      context.clearRect(0, 0, width, height);
      const columns = Math.max(2, Math.ceil(width / cellSize));
      const rows = Math.max(2, Math.ceil(height / cellSize));
      const stepX = width / columns;
      const stepY = height / rows;
      const nodes = Array.from({ length: rows + 1 }, (_, row) =>
        Array.from({ length: columns + 1 }, (_, column) => {
          const pin = Math.min(column / 1.5, (columns - column) / 1.5, 1)
            * Math.min(row / 1.5, (rows - row) / 1.5, 1);
          return gridNode(column * stepX, row * stepY, pin, cursor, intensity, ripples, now);
        }),
      );

      for (let row = 0; row <= rows; row++) {
        for (let column = 0; column <= columns; column++) {
          const node = nodes[row][column];
          if (column < columns) drawLine(context, node, nodes[row][column + 1]);
          if (row < rows) drawLine(context, node, nodes[row + 1][column]);
        }
      }

      for (const row of nodes) {
        for (const { x, y, glow } of row) {
          const radius = mix(1.8, 3.2, glow);
          if (glow > .25) {
            const haloRadius = radius + glow * 6;
            const halo = context.createRadialGradient(x, y, radius * .5, x, y, haloRadius);
            halo.addColorStop(0, highlight(glow * .35));
            halo.addColorStop(1, highlight(0));
            context.fillStyle = halo;
            context.fillRect(x - haloRadius, y - haloRadius, haloRadius * 2, haloRadius * 2);
          }
          context.fillStyle = gridColor(glow, .2, 1);
          context.beginPath();
          context.arc(x, y, radius, 0, Math.PI * 2);
          context.fill();
        }
      }

      for (const ripple of ripples) {
        const age = Math.max(0, now - ripple.started);
        context.strokeStyle = highlight((1 - age / rippleLife) * .34);
        context.lineWidth = 1.5;
        context.beginPath();
        context.arc(ripple.x, ripple.y, age * .4, 0, Math.PI * 2);
        context.stroke();
      }

      const moving = target && cursor && Math.hypot(cursor.x - target.x, cursor.y - target.y) > .25;
      if (moving || intensity !== goal || ripples.length) queueFrame();
    }

    function resize() {
      if (!canvas || !context || !host) return;
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      width = host.clientWidth;
      height = host.clientHeight;
      canvas.width = Math.ceil(width * ratio);
      canvas.height = Math.ceil(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      queueFrame();
    }

    function coordinates(event: MouseEvent): Point {
      const bounds = canvasRef.current?.getBoundingClientRect();
      return { x: event.clientX - (bounds?.left ?? 0), y: event.clientY - (bounds?.top ?? 0) };
    }

    function move(event: PointerEvent) {
      if (motion.matches || event.pointerType === "touch") return;
      target = coordinates(event);
      queueFrame();
    }

    function leave() {
      target = null;
      queueFrame();
    }

    function ripple(event: MouseEvent) {
      if (motion.matches || event.detail === 0) return;
      ripples = [...ripples.slice(-7), { ...coordinates(event), started: performance.now() }];
      queueFrame();
    }

    function updateMotion() {
      target = null;
      cursor = null;
      intensity = 0;
      ripples = [];
      if (frame !== null) window.cancelAnimationFrame(frame);
      frame = null;
      queueFrame();
    }

    const observer = new ResizeObserver(resize);
    observer.observe(host);
    host.addEventListener("pointermove", move, { passive: true });
    host.addEventListener("pointerleave", leave);
    host.addEventListener("click", ripple);
    motion.addEventListener("change", updateMotion);
    resize();
    return () => {
      observer.disconnect();
      host.removeEventListener("pointermove", move);
      host.removeEventListener("pointerleave", leave);
      host.removeEventListener("click", ripple);
      motion.removeEventListener("change", updateMotion);
      if (frame !== null) window.cancelAnimationFrame(frame);
    };
  }, []);

  return <canvas ref={canvasRef} className="game-kinetic-grid" aria-hidden="true" />;
}
