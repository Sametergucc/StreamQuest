"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Moon, Pause, Play, Sun } from "lucide-react";

type Scene = "day" | "night";

// The video pair is the one supplied in the Elsewhere reference.
const footage: Record<Scene, string> = {
  day: "https://cdn.21st.dev/assets/mirror/a6/a639af57ee941fdd518c604efb043501ad0e815dcce9f7efba850998bafa3453.mp4",
  night: "https://cdn.21st.dev/assets/mirror/4b/4badf32b0bc920a2fd1b066182eee89e98d8615f680e01fb19ff62fb56e86872.mp4",
};

const motionQuery = "(prefers-reduced-motion: reduce)";

function subscribeToMotionPreference(onChange: () => void) {
  const media = window.matchMedia(motionQuery);
  media.addEventListener("change", onChange);
  return () => media.removeEventListener("change", onChange);
}

export function CinematicBackdrop() {
  const reducedMotion = useSyncExternalStore(
    subscribeToMotionPreference,
    () => window.matchMedia(motionQuery).matches,
    () => true,
  );
  const [scene, setScene] = useState<Scene>("day");
  const [nightRequested, setNightRequested] = useState(false);
  const [requestedPlayback, setRequestedPlayback] = useState<boolean | null>(null);
  const [mediaReady, setMediaReady] = useState({ day: false, night: false });
  const [mediaFailed, setMediaFailed] = useState({ day: false, night: false });
  const day = useRef<HTMLVideoElement>(null);
  const night = useRef<HTMLVideoElement>(null);
  const sourceEnabled = !reducedMotion || requestedPlayback !== null;
  const playing = requestedPlayback ?? !reducedMotion;
  const visibleScene = scene === "night" && !mediaReady.night && !mediaFailed.night ? "day" : scene;

  useEffect(() => {
    const current = scene === "day" ? day.current : night.current;
    const other = scene === "day" ? night.current : day.current;
    other?.pause();
    if (!current || !sourceEnabled || !playing) {
      current?.pause();
      return;
    }
    let active = true;
    void current.play().catch(() => {
      if (active) setRequestedPlayback(false);
    });
    return () => { active = false; };
  }, [playing, scene, sourceEnabled]);

  function changeScene() {
    if (scene === "day") {
      setNightRequested(true);
      setScene("night");
    } else {
      setScene("day");
    }
  }

  return (
    <>
      <div className="welcome-backdrop" data-scene={scene} aria-hidden="true">
        {sourceEnabled && (["day", "night"] as const).map((key) => {
          if (key === "night" && !nightRequested) return null;
          return (
            <video key={key} ref={key === "day" ? day : night}
              className="welcome-video" data-visible={visibleScene === key && mediaReady[key]}
              src={footage[key]} muted loop playsInline preload="auto"
              onLoadedData={() => setMediaReady((ready) => ({ ...ready, [key]: true }))}
              onError={() => {
                setMediaReady((ready) => ({ ...ready, [key]: false }));
                setMediaFailed((failed) => ({ ...failed, [key]: true }));
              }}
            />
          );
        })}
      </div>
      <div className="welcome-scene-controls" aria-label="Background controls" role="group">
        <button type="button" className="welcome-scene-button" onClick={changeScene}>
          {scene === "day" ? <Moon size={17} aria-hidden="true" /> : <Sun size={17} aria-hidden="true" />}
          {scene === "day" ? "Night view" : "Day view"}
        </button>
        {!mediaFailed[scene] && (
          <button type="button" className="welcome-scene-button welcome-icon-button"
            aria-label={playing ? "Pause background video" : "Play background video"}
            onClick={() => setRequestedPlayback(!playing)}>
            {playing ? <Pause size={17} aria-hidden="true" /> : <Play size={17} aria-hidden="true" />}
          </button>
        )}
      </div>
    </>
  );
}
