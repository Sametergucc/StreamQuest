import { findGame } from "@/lib/games";
import { parseWatchVideo, watchRoomHref, watchRoomTitle } from "@/lib/watch-room";

const maxFormLength = 8192;

export async function POST(request: Request, { params }: { params: Promise<{ game: string }> }) {
  const game = findGame((await params).game);
  if (process.env.NEXT_PUBLIC_DISCOVERY_ONLY !== "true" || !game) {
    return new Response(null, { status: 404 });
  }
  const contentType = request.headers.get("content-type")?.split(";", 1)[0];
  if (contentType !== "application/x-www-form-urlencoded") {
    return new Response(null, { status: 415 });
  }
  if (Number(request.headers.get("content-length")) > maxFormLength) {
    return new Response(null, { status: 413 });
  }

  const reader = request.body?.getReader();
  if (!reader) return new Response(null, { status: 400 });
  const decoder = new TextDecoder();
  let bytes = 0;
  let body = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    bytes += value.byteLength;
    if (bytes > maxFormLength) {
      await reader.cancel();
      return new Response(null, { status: 413 });
    }
    body += decoder.decode(value, { stream: true });
  }
  body += decoder.decode();
  const form = new URLSearchParams(body);
  const titles = form.getAll("title");
  const broadcasts = form.getAll("broadcast");
  const title = titles.length === 1 ? watchRoomTitle(titles[0]) : null;
  const video = broadcasts.length === 1 ? parseWatchVideo(broadcasts[0]) : null;
  const location = title && video
    ? watchRoomHref(game.slug, title, video.video_provider, video.video_id)
    : `/games/${game.slug}?roomError=${title ? "broadcast" : "title"}#broadcast`;

  return new Response(null, { status: 303, headers: { location, "cache-control": "no-store" } });
}
