"""Provision only the authenticated bootstrap streamer in the isolated Devnet demo DB."""

import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.models import User  # noqa: E402


def main() -> None:
    url = os.environ["STREAMQUEST_DATABASE_URL"]
    parsed = urlsplit(url)
    expected = (
        (55449, "/streamquest_devnet_sol")
        if os.getenv("STREAMQUEST_DEVNET_SOL_DEMO") == "1"
        else (55447, "/streamquest_devnet_demo")
    )
    if (
        parsed.hostname != "127.0.0.1"
        or (parsed.port, parsed.path) != expected
        or os.getenv("STREAMQUEST_SOLANA_CLUSTER") != "devnet"
    ):
        raise SystemExit("Use only the dedicated local Devnet demo database")
    engine = create_engine(url)
    with Session(engine) as session:
        streamer = session.scalar(select(User).where(User.wallet == sys.argv[1]))
        if streamer is None:
            raise SystemExit("Authenticate the real streamer wallet first")
        streamer.role = "streamer"
        session.commit()
    engine.dispose()


if __name__ == "__main__":
    main()
