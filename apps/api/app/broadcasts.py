import re
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException

GameSlug = Literal["gta6", "gta5", "cyberpunk-2077", "cs2", "apex-legends", "forza-horizon-5"]


def video_source(url: str) -> tuple[str, str]:
    try:
        source = urlsplit(url.strip())
    except ValueError as exc:
        raise HTTPException(422, "Enter a Twitch channel or YouTube video link.") from exc

    if source.scheme == "https":
        host = source.netloc.lower()
        path = source.path.rstrip("/")
        if host in {"twitch.tv", "www.twitch.tv"} and re.fullmatch(r"/[a-zA-Z0-9_]{4,25}", path):
            channel = path[1:].lower()
            if channel not in {"directory", "downloads", "inventory", "settings", "subscriptions", "videos"}:
                return "twitch", channel
        video_id = None
        if host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
            if path == "/watch":
                ids = parse_qs(source.query).get("v", [])
                video_id = ids[0] if len(ids) == 1 else None
            elif path.startswith("/live/"):
                video_id = path.removeprefix("/live/")
        elif host == "youtu.be":
            video_id = path.removeprefix("/")
        if video_id and re.fullmatch(r"[a-zA-Z0-9_-]{11}", video_id):
            return "youtube", video_id

    raise HTTPException(422, "Enter a Twitch channel or YouTube video link.")
