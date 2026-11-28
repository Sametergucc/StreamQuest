import asyncio
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest
from PIL import Image

from app.config import Settings
from app.evidence_storage import store_stream
from app.verification import EvidenceError, GTA5Adapter, MediaInfo, extract_observations


@pytest.mark.parametrize(
    ("text", "expected", "status"),
    [
        ("RACE RESULTS\n1st DriftKing\n2nd Rival", "DriftKing", "SUCCESS"),
        ("RACE RESULTS\n2nd DriftKing\n1st Rival", "DriftKing", "FAILURE"),
        ("RACE RESULTS\n1st Rival", "DriftKing", "MANUAL_REVIEW"),
        ("RACE RESULTS\nDriftKing", "DriftKing", "MANUAL_REVIEW"),
        ("1st DriftKing", "DriftKing", "MANUAL_REVIEW"),
    ],
)
def test_gta5_race_win_decisions_are_conservative(text, expected, status):
    result = GTA5Adapter().verify_quest(
        expected,
        [{"frame_index": 0, "timestamp_seconds": None, "text": text, "ocr_confidence": 91.0}],
    )
    assert result["status"] == status
    assert result["confidence"] == 91.0
    assert result["confidence_kind"] == "mean_tesseract_word_confidence_uncalibrated"


def test_gta5_conflicting_positions_and_missing_player_go_to_review():
    adapter = GTA5Adapter()
    conflict = adapter.verify_quest(
        "DriftKing",
        [
            {"text": "RACE RESULTS\n1st DriftKing", "ocr_confidence": 90},
            {"text": "RACE RESULTS\n2nd DriftKing", "ocr_confidence": 90},
        ],
    )
    missing = adapter.verify_quest(
        None,
        [{"text": "RACE RESULTS\n1st DriftKing", "ocr_confidence": 90}],
    )
    assert conflict["status"] == "MANUAL_REVIEW"
    assert "contradictory_positions" in conflict["reasons"]
    assert missing["status"] == "MANUAL_REVIEW"
    assert "expected_player_name_not_configured" in missing["reasons"]


def test_gta5_result_marker_and_player_position_must_share_a_frame():
    result = GTA5Adapter().verify_quest(
        "DriftKing",
        [
            {"text": "RACE RESULTS", "ocr_confidence": 91},
            {"text": "1st DriftKing", "ocr_confidence": 91},
        ],
    )
    assert result["status"] == "MANUAL_REVIEW"
    assert "expected_player_not_observed_on_result_screen" in result["reasons"]


@pytest.mark.skipif(
    not os.getenv("STREAMQUEST_TESSERACT_BINARY"),
    reason="Set STREAMQUEST_TESSERACT_BINARY to run licensed GTA V gameplay fixture acceptance",
)
def test_real_gta_gameplay_fixtures_cover_result_and_missing_screen_paths(tmp_path):
    fixture_dir = Path(__file__).parent / "fixtures" / "real_gta"
    cases = [
        ("gta5-race-result-cfx-forum.jpeg", "image/jpeg", "oakesfresh", "SUCCESS", 1, None),
        ("gta5-race-result-gtforums.jpg", "image/jpeg", "bimbi2388", "FAILURE", 2, None),
        (
            "gta5-race-result-gtforums.jpg",
            "image/jpeg",
            "NotAPlayer",
            "MANUAL_REVIEW",
            None,
            "expected_player_not_observed_on_result_screen",
        ),
        (
            "gta5-midrace-no-results-gtaboom.jpg",
            "image/jpeg",
            "Megumin",
            "MANUAL_REVIEW",
            None,
            "race_result_screen_not_detected",
        ),
        (
            "gta5-race-result-ibtimes.png",
            "image/png",
            "Thomasblk2",
            "MANUAL_REVIEW",
            None,
            "race_result_screen_not_detected",
        ),
    ]
    for filename, content_type, expected_player, status, position, reason in cases:
        observations, _version = extract_observations(
            (fixture_dir / filename).resolve(),
            MediaInfo(content_type, None),
            tesseract_binary=os.environ["STREAMQUEST_TESSERACT_BINARY"],
            ffmpeg_binary=os.getenv("STREAMQUEST_FFMPEG_BINARY", "ffmpeg"),
            language=os.getenv("STREAMQUEST_OCR_LANGUAGE", "eng"),
            data_dir=os.getenv("STREAMQUEST_TESSERACT_DATA_DIR"),
            expected_player_name=expected_player,
            working_dir=tmp_path,
        )
        result = GTA5Adapter().verify_quest(expected_player, observations)
        assert result["status"] == status
        assert result["final_position"] == position
        if reason:
            assert reason in result["reasons"]
        else:
            assert result["confidence"] >= GTA5Adapter.minimum_ocr_confidence
            assert result["confidence_kind"] == (
                "minimum_tesseract_position_header_and_player_name_crop_uncalibrated"
            )


def test_private_image_storage_sniffs_content_hashes_and_limits(tmp_path):
    image_path = tmp_path / "sample.png"
    Image.new("RGB", (64, 32), color="white").save(image_path)
    content = image_path.read_bytes()
    settings = Settings(
        database_url="postgresql+psycopg://unused:unused@127.0.0.1/unused",
        reward_mint="11111111111111111111111111111111",
        evidence_storage_dir=str(tmp_path / "private"),
    )

    async def chunks():
        yield content[:9]
        yield content[9:]

    stored = asyncio.run(store_stream(chunks(), "image/png", settings))
    assert stored.content_hash == hashlib.sha256(content).hexdigest()
    assert stored.content_type == "image/png"
    assert stored.duration_seconds is None
    assert stored.path.read_bytes() == content
    small_limit = settings.model_copy(update={"max_evidence_image_bytes": 10})

    async def large_image():
        yield content

    with pytest.raises(EvidenceError, match="size limit"):
        asyncio.run(store_stream(large_image(), "image/png", small_limit))


def test_naive_capture_timestamps_are_rejected_by_request_parser():
    from fastapi import HTTPException

    from app.main import parse_capture_timestamp

    with pytest.raises(HTTPException) as exc:
        parse_capture_timestamp(
            datetime.now(timezone.utc).replace(tzinfo=None).isoformat(), "Capture"
        )
    assert exc.value.status_code == 422


@pytest.mark.skipif(
    not os.getenv("STREAMQUEST_TESSERACT_BINARY")
    or not os.getenv("STREAMQUEST_TESSERACT_DATA_DIR"),
    reason="Set local Tesseract binary and language data paths to run the real OCR smoke test",
)
@pytest.mark.parametrize(("position", "expected"), [("1st", "SUCCESS"), ("2nd", "FAILURE")])
def test_real_tesseract_smoke_on_generated_text_image(position, expected):
    working_dir = Path(
        os.getenv("STREAMQUEST_EVIDENCE_STORAGE_DIR", str(Path.cwd() / "var/private-evidence"))
    ).resolve()
    working_dir.mkdir(parents=True, exist_ok=True)
    image_path = working_dir / "synthetic-result-screen.png"
    image = Image.new("RGB", (1280, 720), "white")
    from PIL import ImageDraw, ImageFont

    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 60)
    draw.text((80, 100), "RACE RESULTS", font=font, fill="black")
    draw.text((80, 260), f"{position} DriftKing", font=font, fill="black")
    image.save(image_path)
    binary = os.environ["STREAMQUEST_TESSERACT_BINARY"]
    observations, _version = extract_observations(
        image_path,
        MediaInfo("image/png", None),
        tesseract_binary=binary,
        language=os.getenv("STREAMQUEST_OCR_LANGUAGE", "eng"),
        ffmpeg_binary=os.getenv("STREAMQUEST_FFMPEG_BINARY", "ffmpeg"),
        data_dir=os.environ["STREAMQUEST_TESSERACT_DATA_DIR"],
        working_dir=working_dir,
    )
    result = GTA5Adapter().verify_quest("DriftKing", observations)
    assert result["status"] == expected
    assert result["confidence"] is not None
    image_path.unlink(missing_ok=True)
