"""Local-only integration helpers; no signing secrets or fabricated financial state."""

import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import Settings  # noqa: E402
from app.db import engine_for  # noqa: E402
from app.models import User  # noqa: E402
from app.verification_worker import process_one_job  # noqa: E402


def main() -> None:
    settings = Settings()
    url = urlsplit(settings.database_url)
    if url.hostname != "127.0.0.1" or url.path != "/streamquest_test":
        raise SystemExit("Use an isolated loopback streamquest_test database")
    engine = engine_for(settings)
    if sys.argv[1] == "roles":
        # Operator role provisioning only; users first authenticate by real wallet signature.
        with Session(engine) as session:
            for wallet, role in json.loads(sys.argv[2]).items():
                if role not in ("streamer", "admin"):
                    raise SystemExit("Unsupported fixture role")
                user = session.scalar(select(User).where(User.wallet == wallet))
                if user is None:
                    raise SystemExit("Authenticate the fixture wallet first")
                user.role = role
            session.commit()
    elif sys.argv[1] == "worker":
        print(json.dumps(process_one_job(settings, engine)))
    elif sys.argv[1] == "derived-image":
        # Re-encode the real Cfx.re screenshot to PNG for a second independent quest upload.
        fixture = (
            Path(__file__).resolve().parents[1]
            / "tests/fixtures/real_gta/gta5-race-result-cfx-forum.jpeg"
        )
        destination = Path(settings.evidence_storage_dir) / "derived-cfx-reencoded.png"
        destination.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(fixture) as image:
            image.save(destination, format="PNG")
        print(destination)
    else:
        raise SystemExit("Unknown helper action")
    engine.dispose()


if __name__ == "__main__":
    main()
