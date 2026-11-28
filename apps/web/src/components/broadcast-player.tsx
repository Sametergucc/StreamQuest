"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { useWalletModal } from "@solana/wallet-adapter-react-ui";
import { ExternalLink, Maximize, Minimize } from "lucide-react";
import type { CommunityStream } from "@/lib/community";
import "./broadcast-player.css";

type BroadcastPlayerProps = {
  video: Pick<CommunityStream, "title" | "video_id" | "video_provider"> & Partial<Pick<CommunityStream, "status">>;
  overlay?: ReactNode;
};

export function BroadcastPlayer({ video, overlay }: BroadcastPlayerProps) {
  const { visible: walletDialogOpen } = useWalletModal();
  const [hostname, setHostname] = useState("");
  const [nativeFullscreen, setNativeFullscreen] = useState(false);
  const [theater, setTheater] = useState(false);
  const stage = useRef<HTMLDivElement>(null);
  const fullscreenButton = useRef<HTMLButtonElement>(null);
  const fullscreen = nativeFullscreen || theater;

  useEffect(() => setHostname(window.location.hostname), []);
  useEffect(() => {
    const updateFullscreen = () => setNativeFullscreen(document.fullscreenElement === stage.current);
    document.addEventListener("fullscreenchange", updateFullscreen);
    return () => document.removeEventListener("fullscreenchange", updateFullscreen);
  }, []);
  useEffect(() => {
    if (fullscreen) fullscreenButton.current?.focus({ preventScroll: true });
  }, [fullscreen]);
  useEffect(() => {
    if (!theater) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !event.defaultPrevented && !walletDialogOpen) setTheater(false);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [theater, walletDialogOpen]);

  async function enterFullscreen() {
    const target = stage.current;
    if (!target) return;
    if (document.fullscreenEnabled && target.requestFullscreen) {
      try {
        await target.requestFullscreen();
        return;
      } catch {
        // Environments that restrict native fullscreen still support the theater layout.
      }
    }
    setTheater(true);
  }

  async function exitFullscreen() {
    if (stage.current && document.fullscreenElement === stage.current) await document.exitFullscreen();
    setTheater(false);
  }

  if (!video.video_id || !video.video_provider) return null;

  const id = encodeURIComponent(video.video_id);
  const twitch = video.video_provider === "twitch";
  const provider = twitch ? "Twitch" : "YouTube";
  const watch = twitch ? `https://www.twitch.tv/${id}` : `https://www.youtube.com/watch?v=${id}`;
  const embed = twitch
    ? (hostname ? `https://player.twitch.tv/?channel=${id}&parent=${encodeURIComponent(hostname)}&autoplay=false` : "")
    : `https://www.youtube.com/embed/${id}?fs=0&playsinline=1`;
  const ended = video.status === "ended";
  const enterFullscreenLabel = overlay ? "Fullscreen with challenges" : "Fullscreen";
  const fullscreenLabel = fullscreen ? "Exit fullscreen" : enterFullscreenLabel;

  return (
    <div className="broadcast-video">
      <div ref={stage} className="broadcast-stage" data-theater={theater} data-provider={video.video_provider}>
        {ended ? <p className="broadcast-stage-message">This broadcast room is closed.</p> : <>
          {embed && <iframe src={embed} title={`${video.title} on ${provider}`}
            allow="autoplay; encrypted-media; fullscreen 'none'; picture-in-picture"
            referrerPolicy="strict-origin-when-cross-origin" />}
          {twitch && <p className="broadcast-stage-message broadcast-fallback">
            Rotate your screen or <a href={watch} target="_blank" rel="noopener noreferrer">open Twitch</a> to watch.
          </p>}
        </>}
        {(!ended || fullscreen) && (
          <button type="button" ref={fullscreenButton} className="broadcast-stage-fullscreen"
            aria-label={fullscreenLabel} title={fullscreenLabel}
            onClick={() => void (fullscreen ? exitFullscreen() : enterFullscreen())}>
            {fullscreen ? <Minimize size={16} aria-hidden="true" /> : <Maximize size={16} aria-hidden="true" />}
          </button>
        )}
        {overlay && <div className="broadcast-overlay">{overlay}</div>}
      </div>
      <div hidden={fullscreen}>
        <a className="broadcast-provider-link" href={watch} target="_blank" rel="noopener noreferrer">
          Open on {provider} <ExternalLink size={13} aria-hidden="true" />
        </a>
      </div>
    </div>
  );
}
