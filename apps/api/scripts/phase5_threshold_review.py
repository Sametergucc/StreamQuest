"""Review thresholds on real screenshots and explicitly derived resolution variants."""

import json
import os
import sys
import tempfile
from pathlib import Path

from PIL import Image

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from app.verification import GTA5Adapter, MediaInfo, extract_observations  # noqa: E402
from scripts.phase5_real_gta_fixture_acceptance import CASES, FIXTURES  # noqa: E402


def main() -> int:
    rows = []
    failures = []
    root = API_ROOT / "var" / "private-evidence" / "threshold-review"
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        for filename, mime, player, truth, position, _reason in CASES:
            for scale in (1.0, 0.75, 0.5):
                source = FIXTURES / filename
                if scale != 1:
                    with Image.open(source) as image:
                        size = tuple(max(1, round(value * scale)) for value in image.size)
                        source = Path(temp) / "derived-resolution.png"
                        image.resize(size, Image.Resampling.LANCZOS).save(source)
                    mime = "image/png"
                observations, engine = extract_observations(
                    source,
                    MediaInfo(mime, None),
                    tesseract_binary=os.getenv("STREAMQUEST_TESSERACT_BINARY", "tesseract"),
                    ffmpeg_binary=os.getenv("STREAMQUEST_FFMPEG_BINARY", "ffmpeg"),
                    data_dir=os.getenv("STREAMQUEST_TESSERACT_DATA_DIR"),
                    expected_player_name=player,
                    working_dir=Path(temp),
                )
                for threshold in (55, 65, 75):
                    adapter = GTA5Adapter()
                    adapter.minimum_ocr_confidence = threshold
                    result = adapter.verify_quest(player, observations)
                    safe = result["status"] == "MANUAL_REVIEW" or (
                        result["status"] == truth and result["final_position"] == position
                    )
                    record = {
                        "fixture": filename,
                        "player": player,
                        "derived_scale": scale,
                        "threshold": threshold,
                        "engine": engine,
                        "status": result["status"],
                        "position": result["final_position"],
                        "score": result["confidence"],
                        "safe": safe,
                    }
                    rows.append(record)
                    if not safe:
                        failures.append(record)
    report = {"independent_source_images": 4, "ocr_observations": 15, "evaluations": rows}
    destination = API_ROOT.parents[1] / "docs" / "PHASE5_THRESHOLD_RESULTS.json"
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded {len(rows)} threshold evaluations; unsafe decisions: {len(failures)}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
