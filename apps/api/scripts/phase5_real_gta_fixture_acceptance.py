"""Run the real GTA V screenshot acceptance set without a database."""

import os
import sys
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from app.verification import GTA5Adapter, MediaInfo, extract_observations  # noqa: E402


FIXTURES = API_ROOT / "tests" / "fixtures" / "real_gta"
CASES = (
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
)


def main() -> int:
    tesseract_binary = os.getenv("STREAMQUEST_TESSERACT_BINARY", "tesseract")
    ffmpeg_binary = os.getenv("STREAMQUEST_FFMPEG_BINARY", "ffmpeg")
    language = os.getenv("STREAMQUEST_OCR_LANGUAGE", "eng")
    data_dir = os.getenv("STREAMQUEST_TESSERACT_DATA_DIR")
    failures = 0

    for filename, content_type, expected, expected_status, expected_position, reason in CASES:
        path = FIXTURES / filename
        observations, version = extract_observations(
            path,
            MediaInfo(content_type, None),
            tesseract_binary=tesseract_binary,
            ffmpeg_binary=ffmpeg_binary,
            language=language,
            data_dir=data_dir,
            expected_player_name=expected,
            working_dir=FIXTURES,
        )
        result = GTA5Adapter().verify_quest(expected, observations)
        passed = (
            result["status"] == expected_status
            and result["final_position"] == expected_position
            and (reason is None or reason in result["reasons"])
        )
        outcome = "PASS" if passed else "FAIL"
        print(
            f"{outcome} {filename} expected={expected} status={result['status']} "
            f"position={result['final_position']} confidence={result['confidence']} "
            f"reasons={','.join(result['reasons']) or 'none'} engine={version}"
        )
        failures += int(not passed)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
