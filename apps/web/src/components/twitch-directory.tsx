"use client";

import { useState } from "react";
import { ExternalLink, Play, X } from "lucide-react";
import { BroadcastPlayer } from "@/components/broadcast-player";
import type { GameSlug } from "@/lib/games";
import { twitchCategories } from "@/lib/twitch-channels";

export function TwitchDirectory({ game }: { game: GameSlug }) {
  const [selected, setSelected] = useState<string | null>(null);
  const { slug, channels } = twitchCategories[game];

  return (
    <section className="game-pane twitch-directory" aria-labelledby="twitch-heading">
      <div className="game-pane-heading">
        <h2 id="twitch-heading">Twitch channels</h2>
        <a className="game-nav-link" href={`https://www.twitch.tv/directory/category/${slug}`}
          target="_blank" rel="noopener noreferrer">
          Browse live on Twitch <ExternalLink size={14} aria-hidden="true" />
        </a>
      </div>
      <ul className="twitch-channel-list">
        {channels.map((channel) => {
          const active = selected === channel;
          return (
            <li key={channel}>
              <button type="button" className="game-button twitch-channel"
                aria-label={active ? `Close ${channel} player` : `Watch ${channel}`}
                aria-controls="twitch-directory-player" aria-expanded={active}
                onClick={() => setSelected(active ? null : channel)}>
                <span>{channel}</span>
                {active ? <X size={18} aria-hidden="true" /> : <Play size={18} aria-hidden="true" />}
              </button>
            </li>
          );
        })}
      </ul>
      <div id="twitch-directory-player" hidden={!selected}>
        {selected && (
          <BroadcastPlayer key={selected} video={{ title: selected, video_id: selected, video_provider: "twitch" }} />
        )}
      </div>
    </section>
  );
}
