export const games = [
  { slug: "gta6", title: "Grand Theft Auto VI", shortTitle: "GTA VI", genre: "Open world", color: "#a34b79", position: "50% 25%" },
  { slug: "gta5", title: "Grand Theft Auto V", shortTitle: "GTA V", genre: "Open world", color: "#435f37", position: "50% 45%" },
  { slug: "cyberpunk-2077", title: "Cyberpunk 2077", shortTitle: "Cyberpunk 2077", genre: "Action RPG", color: "#676017", position: "55% 48%" },
  { slug: "cs2", title: "Counter-Strike 2", shortTitle: "Counter-Strike 2", genre: "Tactical shooter", color: "#805b29", position: "52% 46%" },
  { slug: "apex-legends", title: "Apex Legends", shortTitle: "Apex Legends", genre: "Battle royale", color: "#a44331", position: "50% 50%" },
  { slug: "forza-horizon-5", title: "Forza Horizon 5", shortTitle: "Forza Horizon 5", genre: "Racing", color: "#316079", position: "50% 50%" },
] as const;

export type Game = typeof games[number];
export type GameSlug = Game["slug"];

export function findGame(slug: string) {
  return games.find((game) => game.slug === slug);
}

export function gameArt(game: Game) {
  return `/games/${game.slug}.jpg`;
}
