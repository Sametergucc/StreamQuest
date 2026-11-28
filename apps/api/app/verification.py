"""Bounded OCR pipeline and deterministic GTA V race-result adapter."""

import csv
import json
import os
import re
import subprocess
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError


MAX_IMAGE_PIXELS = 40_000_000
MAX_VIDEO_FRAMES = 12
MAX_FRAME_SIDE = 1600
MAX_OCR_SECONDS_PER_FRAME = 8
MAX_RESULT_TABLE_FRAMES = 2
MAX_RESULT_ROWS_TO_SCAN = 5
MAX_RESULT_REGION_OCR_SECONDS = 2
RESULT_TABLE_DETECTION_SIDE = 1000
RESULT_TABLE_UPSCALE = 5
ADAPTER_VERSION = "gta5-race-win-v1"
ENGINE_VERSION = "tesseract-tsv-v1"


class EvidenceError(ValueError):
    """A media upload is invalid or exceeds configured bounds."""


class OCRUnavailable(RuntimeError):
    """The configured OCR or video tool is unavailable."""


def _external_path(path: str | Path, binary: str) -> str:
    value = str(path)
    if not binary.lower().endswith(".exe") or re.match(r"^[A-Za-z]:\\", value):
        return value
    resolved = Path(path).resolve()
    parts = resolved.parts
    if len(parts) >= 4 and parts[1].lower() == "mnt" and len(parts[2]) == 1:
        return f"{parts[2].upper()}:\\" + "\\".join(parts[3:])
    if os.name == "nt":
        return str(resolved)
    raise OCRUnavailable(
        "Windows media tools require evidence and temporary files on a mounted Windows drive"
    )


@dataclass(frozen=True)
class MediaInfo:
    content_type: str
    duration_seconds: float | None


def _run(command: list[str], timeout: int, label: str) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OCRUnavailable(f"{label} is unavailable or exceeded its time limit") from exc
    if result.returncode != 0:
        message = result.stderr[-500:].strip()
        if label == "Tesseract OCR":
            raise OCRUnavailable(
                "Tesseract could not process this evidence" + (f": {message}" if message else "")
            )
        raise EvidenceError(f"{label} rejected the media" + (f": {message}" if message else ""))
    return result


def _sniff_content_type(path: Path) -> str:
    with path.open("rb") as file:
        header = file.read(16)
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "image/webp"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return "video/mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    raise EvidenceError("Only PNG, JPEG, WebP, MP4, and WebM evidence is supported")


def inspect_media(
    path: Path,
    *,
    ffprobe_binary: str,
    max_image_bytes: int,
    max_video_bytes: int,
    max_video_seconds: int,
) -> MediaInfo:
    size = path.stat().st_size
    content_type = _sniff_content_type(path)
    if content_type.startswith("image/"):
        if size > max_image_bytes:
            raise EvidenceError("Image exceeds the upload size limit")
        try:
            with Image.open(path) as image:
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise EvidenceError("Image dimensions exceed the pixel limit")
                if getattr(image, "n_frames", 1) != 1:
                    raise EvidenceError("Animated images are not supported")
                image.verify()
        except (OSError, UnidentifiedImageError) as exc:
            raise EvidenceError("Image is corrupt or unsupported") from exc
        return MediaInfo(content_type, None)

    if size > max_video_bytes:
        raise EvidenceError("Video exceeds the upload size limit")
    probe = _run(
        [
            ffprobe_binary,
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type",
            "-of",
            "json",
            _external_path(path, ffprobe_binary),
        ],
        timeout=8,
        label="ffprobe",
    )
    try:
        metadata = json.loads(probe.stdout)
        duration = float(metadata["format"]["duration"])
        has_video = any(stream.get("codec_type") == "video" for stream in metadata["streams"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise EvidenceError("Video metadata is invalid") from exc
    if not has_video or not 1 <= duration <= max_video_seconds:
        raise EvidenceError(
            "Video must contain a picture and be between 1 second and the configured limit"
        )
    return MediaInfo(content_type, duration)


def _prepare_image(source: Path, destination: Path) -> None:
    with Image.open(source) as image:
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise EvidenceError("Image dimensions exceed the pixel limit")
        frame = ImageOps.grayscale(image.convert("RGB"))
        frame = ImageOps.autocontrast(frame)
        frame.thumbnail((MAX_FRAME_SIDE * 2, MAX_FRAME_SIDE * 2))
        frame.save(destination, format="PNG", optimize=True)


def _video_frames(path: Path, duration: float, ffmpeg_binary: str, output: Path) -> list[Path]:
    fps = min(2.0, max(0.1, MAX_VIDEO_FRAMES / duration))
    pattern = output / "frame-%02d.png"
    _run(
        [
            ffmpeg_binary,
            "-nostdin",
            "-v",
            "error",
            "-i",
            _external_path(path, ffmpeg_binary),
            "-an",
            "-vf",
            f"fps={fps:.6f},scale='min({MAX_FRAME_SIDE},iw)':-2",
            "-frames:v",
            str(MAX_VIDEO_FRAMES),
            "-y",
            _external_path(pattern, ffmpeg_binary),
        ],
        timeout=20,
        label="ffmpeg",
    )
    frames = sorted(output.glob("frame-*.png"))
    if not frames or len(frames) > MAX_VIDEO_FRAMES:
        raise EvidenceError("Video frame extraction failed its frame limit")
    return frames


def _ocr_frame(
    path: Path,
    tesseract_binary: str,
    language: str,
    data_dir: str | None,
    *,
    psm: int = 6,
    timeout_seconds: int = MAX_OCR_SECONDS_PER_FRAME,
) -> tuple[str, float | None]:
    command = [
        tesseract_binary,
        _external_path(path, tesseract_binary),
        "stdout",
        "-l",
        language,
        "--psm",
        str(psm),
        "-c",
        "tessedit_create_tsv=1",
    ]
    if data_dir:
        command.extend(["--tessdata-dir", _external_path(data_dir, tesseract_binary)])
    result = _run(
        command,
        timeout=timeout_seconds,
        label="Tesseract OCR",
    )
    # Tesseract TSV is tab-delimited, but OCR text can contain literal quotes.
    # Disable CSV quote handling so those characters cannot merge TSV records.
    rows = csv.DictReader(result.stdout.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE)
    lines: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    scores: list[float] = []
    for row in rows:
        word = (row.get("text") or "").strip()
        try:
            confidence = float(row.get("conf", "-1"))
        except ValueError:
            confidence = -1
        if word and confidence >= 0:
            key = (row.get("block_num", ""), row.get("par_num", ""), row.get("line_num", ""))
            lines[key].append(word)
            scores.append(confidence)
    return "\n".join(" ".join(words) for words in lines.values()), (
        sum(scores) / len(scores) if scores else None
    )


def _find_gta_position_band(source: Image.Image) -> tuple[int, int, int, int] | None:
    original_width, original_height = source.size
    reduced = source.convert("RGB")
    reduced.thumbnail((RESULT_TABLE_DETECTION_SIDE, RESULT_TABLE_DETECTION_SIDE))
    width, height = reduced.size
    pixels = reduced.load()
    candidate_rows: list[tuple[int, int, int, int]] = []
    minimum_width = int(width * 0.30)
    for y in range(height):
        pink_x: list[int] = []
        for x in range(width):
            red, green, blue = pixels[x, y]
            if (
                red > 170
                and green < 155
                and blue > 130
                and red > green * 1.25
                and blue > green * 1.2
            ):
                pink_x.append(x)
        if len(pink_x) >= minimum_width:
            candidate_rows.append((y, min(pink_x), max(pink_x), len(pink_x)))

    bands: list[list[tuple[int, int, int, int]]] = []
    for row in candidate_rows:
        if not bands or row[0] > bands[-1][-1][0] + 1:
            bands.append([row])
        else:
            bands[-1].append(row)
    if not bands:
        return None
    band = max(bands, key=lambda rows: max(row[3] for row in rows) * len(rows))
    top = band[0][0]
    bottom = band[-1][0] + 1
    left = min(row[1] for row in band)
    right = max(row[2] for row in band) + 1
    if bottom - top < max(5, int(height * 0.01)) or right - left < minimum_width:
        return None

    scale_x = original_width / width
    scale_y = original_height / height
    return (
        max(0, int(left * scale_x)),
        max(0, int(top * scale_y)),
        min(original_width, int(right * scale_x)),
        min(original_height, int(bottom * scale_y)),
    )


def _ocr_region(
    source: Image.Image,
    box: tuple[int, int, int, int],
    destination: Path,
    *,
    tesseract_binary: str,
    language: str,
    data_dir: str | None,
    psm: int,
) -> tuple[str, float | None]:
    left, top, right, bottom = box
    left = max(0, min(source.width, left))
    right = max(left, min(source.width, right))
    top = max(0, min(source.height, top))
    bottom = max(top, min(source.height, bottom))
    if right <= left or bottom <= top:
        return "", None
    crop = ImageOps.autocontrast(
        ImageOps.grayscale(source.crop((left, top, right, bottom)).convert("RGB"))
    )
    crop = crop.resize(
        (crop.width * RESULT_TABLE_UPSCALE, crop.height * RESULT_TABLE_UPSCALE),
        Image.Resampling.LANCZOS,
    )
    crop.save(destination, format="PNG", optimize=True)
    return _ocr_frame(
        destination,
        tesseract_binary,
        language,
        data_dir,
        psm=psm,
        timeout_seconds=MAX_RESULT_REGION_OCR_SECONDS,
    )


def _extract_gta_result_table(
    path: Path,
    working_dir: Path,
    *,
    expected_player_name: str | None,
    tesseract_binary: str,
    language: str,
    data_dir: str | None,
    frame_index: int,
) -> dict | None:
    try:
        with Image.open(path) as image:
            source = image.convert("RGB")
    except (OSError, UnidentifiedImageError):
        return None
    band = _find_gta_position_band(source)
    if band is None:
        return None
    left, top, _right, bottom = band
    width = source.width
    band_height = bottom - top
    header_text, header_confidence = _ocr_region(
        source,
        (left + int(width * 0.07), top, left + int(width * 0.15), bottom),
        working_dir / f"result-header-{frame_index}.png",
        tesseract_binary=tesseract_binary,
        language=language,
        data_dir=data_dir,
        psm=7,
    )
    if not _contains_name(header_text, "POSITION"):
        return None

    table = {
        "detected": True,
        "header_text": header_text,
        "header_ocr_confidence": header_confidence,
        "position_source": "row_order_under_position_header",
        "rows": [],
    }
    if not expected_player_name:
        return table

    first_row_top = bottom + int(band_height * 0.35)
    row_height = max(8, int(round(band_height * 1.07)))
    name_left = left + int(width * 0.026)
    name_right = left + int(width * 0.078)
    for position in range(1, MAX_RESULT_ROWS_TO_SCAN + 1):
        row_top = first_row_top + (position - 1) * row_height
        row_bottom = row_top + row_height
        if row_bottom > source.height:
            break
        player_text, player_confidence = _ocr_region(
            source,
            (name_left, row_top, name_right, row_bottom),
            working_dir / f"result-row-{frame_index}-{position}.png",
            tesseract_binary=tesseract_binary,
            language=language,
            data_dir=data_dir,
            psm=7,
        )
        table["rows"].append(
            {
                "position": position,
                "player_name": player_text.strip(),
                "player_name_ocr_confidence": player_confidence,
            }
        )
        if player_text and _contains_name(player_text, expected_player_name):
            break
    return table


def extract_observations(
    path: Path,
    media: MediaInfo,
    *,
    tesseract_binary: str,
    ffmpeg_binary: str,
    language: str = "eng",
    data_dir: str | None = None,
    expected_player_name: str | None = None,
    working_dir: Path | None = None,
) -> tuple[list[dict], str]:
    try:
        version = _run(
            [tesseract_binary, "--version"], timeout=3, label="Tesseract"
        ).stdout.splitlines()[0]
    except IndexError as exc:
        raise OCRUnavailable("Tesseract did not report its version") from exc
    with tempfile.TemporaryDirectory(
        prefix="streamquest-ocr-", dir=str(working_dir) if working_dir else None
    ) as temp:
        work = Path(temp)
        if media.content_type.startswith("image/"):
            source_frames = [path]
            sampled_fps = None
        else:
            duration = media.duration_seconds or 0
            sampled_fps = min(2.0, max(0.1, MAX_VIDEO_FRAMES / duration))
            source_frames = _video_frames(path, duration, ffmpeg_binary, work)
        observations: list[dict] = []
        result_table_frames = 0
        for index, frame_path in enumerate(source_frames):
            prepared = work / f"ocr-{index:02d}.png"
            _prepare_image(frame_path, prepared)
            text, confidence = _ocr_frame(prepared, tesseract_binary, language, data_dir)
            result_table = None
            if result_table_frames < MAX_RESULT_TABLE_FRAMES:
                result_table = _extract_gta_result_table(
                    frame_path,
                    work,
                    expected_player_name=expected_player_name,
                    tesseract_binary=tesseract_binary,
                    language=language,
                    data_dir=data_dir,
                    frame_index=index,
                )
                if result_table is not None:
                    result_table_frames += 1
            observation = {
                "frame_index": index,
                "timestamp_seconds": (
                    round(index / sampled_fps, 3) if sampled_fps is not None else None
                ),
                "text": text,
                "ocr_confidence": round(confidence, 2) if confidence is not None else None,
            }
            if result_table is not None:
                observation["race_result_table"] = result_table
            observations.append(observation)
    return observations, version


def _contains_name(line: str, expected_name: str) -> bool:
    expected = re.findall(r"[^\W_]+", expected_name.casefold(), flags=re.UNICODE)
    observed = re.findall(r"[^\W_]+", line.casefold(), flags=re.UNICODE)
    return bool(expected) and any(
        observed[index : index + len(expected)] == expected for index in range(len(observed))
    )


class GTA5Adapter:
    supported_quest_types = frozenset({"RACE_WIN"})
    minimum_ocr_confidence = 55.0

    def verify_quest(self, expected_player_name: str | None, observations: list[dict]) -> dict:
        text = "\n".join(str(item.get("text") or "") for item in observations)
        frame_confidence_values = [
            float(item["ocr_confidence"])
            for item in observations
            if item.get("ocr_confidence") is not None
        ]
        frame_confidence = (
            round(sum(frame_confidence_values) / len(frame_confidence_values), 2)
            if frame_confidence_values
            else None
        )
        result_tables = [
            item["race_result_table"]
            for item in observations
            if isinstance(item.get("race_result_table"), dict)
            and item["race_result_table"].get("detected")
        ]
        observed_confidence = frame_confidence
        confidence_kind = "mean_tesseract_word_confidence_uncalibrated"
        reasons: list[str] = []
        if not result_tables and (not observations or not text.strip()):
            reasons.append("missing_ocr_text")
        if not expected_player_name:
            reasons.append("expected_player_name_not_configured")
        if not result_tables and (
            observed_confidence is None or observed_confidence < self.minimum_ocr_confidence
        ):
            reasons.append("low_ocr_confidence")

        positions: set[int] = set()
        result_screen_seen = bool(result_tables)
        expected_player_on_result = False
        if result_tables:
            table_confidences: list[float] = []
            for table in result_tables:
                try:
                    header_confidence = float(table["header_ocr_confidence"])
                except (KeyError, TypeError, ValueError):
                    header_confidence = None
                for row in table.get("rows", []):
                    player_text = str(row.get("player_name") or "")
                    if not expected_player_name or not _contains_name(
                        player_text, expected_player_name
                    ):
                        continue
                    expected_player_on_result = True
                    try:
                        positions.add(int(row["position"]))
                    except (KeyError, TypeError, ValueError):
                        continue
                    try:
                        player_confidence = float(row["player_name_ocr_confidence"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if header_confidence is not None:
                        table_confidences.append(min(header_confidence, player_confidence))
            if table_confidences:
                observed_confidence = round(max(table_confidences), 2)
                confidence_kind = (
                    "minimum_tesseract_position_header_and_player_name_crop_uncalibrated"
                )
            elif expected_player_on_result:
                observed_confidence = None
            if observed_confidence is None or observed_confidence < self.minimum_ocr_confidence:
                reasons.append("low_ocr_confidence")
        else:
            for item in observations:
                frame_text = str(item.get("text") or "")
                frame_has_result_screen = any(
                    re.search(r"\bRACE\s+RESULTS?\b|\bRESULTS\s+SUMMARY\b", line, re.I)
                    for line in frame_text.splitlines()
                )
                result_screen_seen = result_screen_seen or frame_has_result_screen
                if not frame_has_result_screen:
                    continue
                for line in frame_text.splitlines():
                    if not expected_player_name or not _contains_name(line, expected_player_name):
                        continue
                    expected_player_on_result = True
                    positions.update(
                        int(match.group(1))
                        for match in re.finditer(
                            r"\b(?:POSITION\s*[:#]?\s*|#\s*)(\d{1,2})\b", line, re.I
                        )
                    )
                    positions.update(
                        int(match.group(1))
                        for match in re.finditer(r"\b(\d{1,2})\s*(?:ST|ND|RD|TH)\b", line, re.I)
                    )
                    if re.search(r"\b(?:1|[IL])\s*ST\b", line, re.I):
                        positions.add(1)
        if not result_screen_seen:
            reasons.append("race_result_screen_not_detected")
        if expected_player_name and not expected_player_on_result:
            reasons.append("expected_player_not_observed_on_result_screen")
        if len(positions) > 1:
            reasons.append("contradictory_positions")
        elif not positions:
            reasons.append("final_position_not_detected")
        elif next(iter(positions)) < 1:
            reasons.append("invalid_final_position")

        if reasons:
            status = "MANUAL_REVIEW"
        elif next(iter(positions)) == 1:
            status = "SUCCESS"
        else:
            status = "FAILURE"
        return {
            "status": status,
            "game": "gta5",
            "quest_type": "RACE_WIN",
            "observations": observations,
            "final_position": next(iter(positions)) if len(positions) == 1 else None,
            "expected_player_name": expected_player_name,
            "confidence": observed_confidence,
            "confidence_kind": confidence_kind,
            "frame_ocr_confidence": frame_confidence if result_tables else None,
            "requires_manual_review": status == "MANUAL_REVIEW",
            "reasons": reasons,
            "adapter_version": ADAPTER_VERSION,
        }
