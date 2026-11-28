"""Private, size-bounded local evidence storage."""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from app.config import Settings
from app.verification import EvidenceError, MediaInfo, inspect_media


EXTENSIONS = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
}


@dataclass(frozen=True)
class StoredEvidence:
    storage_key: str
    path: Path
    content_hash: str
    content_type: str
    size_bytes: int
    duration_seconds: float | None


def private_storage_root(settings: Settings) -> Path:
    root = Path(settings.evidence_storage_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    return root


async def store_stream(
    chunks,
    claimed_content_type: str,
    settings: Settings,
) -> StoredEvidence:
    root = private_storage_root(settings)
    staged_path = root / f".{uuid4().hex}.part"
    digest = hashlib.sha256()
    size = 0
    try:
        with staged_path.open("xb") as destination:
            try:
                staged_path.chmod(0o600)
            except OSError:
                pass
            async for chunk in chunks:
                if not chunk:
                    continue
                size += len(chunk)
                if size > settings.max_evidence_video_bytes:
                    raise EvidenceError("Evidence exceeds the maximum upload size")
                digest.update(chunk)
                destination.write(chunk)
        if size == 0:
            raise EvidenceError("Evidence upload is empty")
        media: MediaInfo = inspect_media(
            staged_path,
            ffprobe_binary=settings.ffprobe_binary,
            max_image_bytes=settings.max_evidence_image_bytes,
            max_video_bytes=settings.max_evidence_video_bytes,
            max_video_seconds=settings.max_evidence_video_seconds,
        )
        if claimed_content_type.split(";", 1)[0].strip().lower() != media.content_type:
            raise EvidenceError("Content-Type does not match the uploaded media")
        key = f"{uuid4().hex}{EXTENSIONS[media.content_type]}"
        final_path = root / key
        os.replace(staged_path, final_path)
        return StoredEvidence(
            storage_key=key,
            path=final_path,
            content_hash=digest.hexdigest(),
            content_type=media.content_type,
            size_bytes=size,
            duration_seconds=media.duration_seconds,
        )
    except Exception:
        staged_path.unlink(missing_ok=True)
        raise
