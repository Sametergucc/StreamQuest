"""Check versionable files for high-confidence secret material without printing matches."""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def main() -> int:
    files = (
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
        )
        .decode()
        .split("\0")
    )
    findings = []
    checked = 0
    for name in filter(None, files):
        path = ROOT / name
        if not path.is_file() or path.suffix.lower() in {".jpg", ".jpeg", ".png", ".mp4", ".webm"}:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        checked += 1
        if re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]+?-----END", content):
            findings.append({"file": name, "kind": "private_key_block"})
        if path.suffix == ".json":
            try:
                data = json.loads(content)
                if (
                    isinstance(data, list)
                    and len(data) == 64
                    and all(type(n) is int and 0 <= n <= 255 for n in data)
                ):
                    findings.append({"file": name, "kind": "solana_keypair_array"})
            except json.JSONDecodeError:
                pass
    report = {
        "scope": "Git versionable files only; heuristic check, not a credential audit",
        "files_checked": checked,
        "findings": findings,
    }
    (ROOT / "docs/PHASE7_SECRET_CHECK.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Checked {checked} versionable text files; high-confidence secret findings: {len(findings)}"
    )
    return bool(findings)


if __name__ == "__main__":
    raise SystemExit(main())
