import type { GameSlug } from "@/lib/games";

type TwitchCategory = {
  slug: string;
  channels: readonly [string, string, string];
};

// Channel picks from Twitch's public Live Channels tabs, checked on 2026-11-28.
export const twitchCategories: Record<GameSlug, TwitchCategory> = {
  gta6: {
    slug: "grand-theft-auto-vi",
    channels: ["serinkaya", "akslepios7", "sirexclusive"],
  },
  gta5: {
    slug: "grand-theft-auto-v",
    channels: ["djkanzer", "adeson1k", "jadenx132"],
  },
  "cyberpunk-2077": {
    slug: "cyberpunk-2077",
    channels: ["temr3n", "tehbebe", "toomuchcyanide"],
  },
  cs2: {
    slug: "counter-strike",
    channels: ["rootthegamer", "pgl", "xluckylukee"],
  },
  "apex-legends": {
    slug: "apex-legends",
    channels: ["zeyzta", "wuulzz", "extesyy"],
  },
  "forza-horizon-5": {
    slug: "forza-horizon-5",
    channels: ["tpc_patr1ck", "vovan777785", "luckyluchiano18165"],
  },
};
