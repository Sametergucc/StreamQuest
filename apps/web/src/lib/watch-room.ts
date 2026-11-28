import type { GameSlug } from "@/lib/games";

type VideoProvider = "twitch" | "youtube";
type WatchVideo = { video_provider: VideoProvider; video_id: string };

const reservedTwitchPaths = new Set(["directory", "downloads", "inventory", "settings", "subscriptions", "videos"]);

export function watchVideo(provider: string | undefined, id: string | undefined): WatchVideo | null {
  if (!id) return null;
  if (provider === "youtube" && /^[a-zA-Z0-9_-]{11}$/.test(id)) {
    return { video_provider: provider, video_id: id };
  }
  const channel = id.toLowerCase();
  if (provider === "twitch" && /^[a-z0-9_]{3,25}$/.test(channel) && !reservedTwitchPaths.has(channel)) {
    return { video_provider: provider, video_id: channel };
  }
  return null;
}

export function parseWatchVideo(value: string) {
  const input = value.trim();
  if (!input || input.length > 512) return null;
  let url: URL;
  try {
    url = new URL(/^[a-z][a-z0-9+.-]*:/i.test(input) ? input : `https://${input}`);
  } catch {
    return null;
  }
  if (url.protocol !== "https:" || url.port || url.username || url.password) return null;

  const path = url.pathname.replace(/\/$/, "");
  if (["twitch.tv", "www.twitch.tv", "m.twitch.tv"].includes(url.hostname)) {
    return watchVideo("twitch", path.slice(1));
  }
  if (url.hostname === "youtu.be") return watchVideo("youtube", path.slice(1));
  if (["youtube.com", "www.youtube.com", "m.youtube.com"].includes(url.hostname)) {
    if (path.startsWith("/live/")) return watchVideo("youtube", path.slice(6));
    if (path.startsWith("/shorts/")) return watchVideo("youtube", path.slice(8));
    if (path === "/watch") {
      const ids = url.searchParams.getAll("v");
      if (ids.length === 1) return watchVideo("youtube", ids[0]);
    }
  }
  return null;
}

export function watchRoomTitle(value: string | undefined) {
  const title = value?.trim();
  return title && title.length <= 120 ? title : null;
}

export function watchRoomHref(game: GameSlug, title: string, provider: VideoProvider, videoId: string) {
  const query = new URLSearchParams({ title, provider, video: videoId });
  return `/games/${encodeURIComponent(game)}/watch?${query}`;
}
