"""Create an explicitly labeled local development stream using real signed login."""

import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

import httpx
from solders.keypair import Keypair
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.models import User  # noqa: E402


def main() -> None:
    database_url = os.environ["STREAMQUEST_DATABASE_URL"]
    parsed = urlsplit(database_url)
    if (
        parsed.hostname != "127.0.0.1"
        or parsed.port != 55448
        or parsed.path != "/streamquest_local_app"
        or os.environ.get("STREAMQUEST_SOLANA_CLUSTER") != "localnet"
        or os.environ.get("STREAMQUEST_SOLANA_RPC_URL") != "http://127.0.0.1:8899"
    ):
        raise SystemExit("Use only the isolated local development services")
    root = Path(__file__).resolve().parents[3]
    runtime_path = root / "blockchain/var/private-local/runtime.json"
    state = json.loads(runtime_path.read_text())
    signer = Keypair.from_json(Path(os.environ["ANCHOR_WALLET"]).read_text())
    wallet = str(signer.pubkey())
    if state["cluster"] != "localnet" or wallet != state["streamer_wallet"]:
        raise SystemExit("Local bootstrap wallet does not match the saved configuration")
    with httpx.Client(
        base_url="http://127.0.0.1:8001/api/v1", trust_env=False, timeout=30
    ) as client:
        challenge = client.post("/auth/challenge", json={"wallet": wallet, "cluster": "localnet"})
        challenge.raise_for_status()
        message = challenge.json()["data"]["message"]
        authentication = client.post(
            "/auth/verify",
            json={
                "wallet": wallet,
                "message": message,
                "signature": str(signer.sign_message(message.encode())),
            },
        )
        authentication.raise_for_status()
        engine = create_engine(database_url)
        try:
            with Session(engine) as session:
                user = session.scalar(select(User).where(User.wallet == wallet))
                if user is None:
                    raise SystemExit("The local streamer must authenticate first")
                if user.role == "viewer":
                    user.role = "streamer"
                    session.commit()
        finally:
            engine.dispose()
        if state.get("stream_id"):
            stream = client.get(f"/streams/{state['stream_id']}")
            stream.raise_for_status()
        else:
            stream = client.post(
                "/streams", json={"title": "Local development stream — no live broadcast"}
            )
            stream.raise_for_status()
            state["stream_id"] = stream.json()["data"]["id"]
            runtime_path.write_text(json.dumps(state, indent=2) + "\n")
    env_path = root / "apps/web/.env.local"
    previous = env_path.read_text() if env_path.exists() else ""
    backup_path = runtime_path.parent / "web-env-before-local.txt"
    if previous and not backup_path.exists():
        backup_path.write_text(previous)
    values = {
        "NEXT_PUBLIC_API_URL": "http://localhost:8001/api/v1",
        "NEXT_PUBLIC_SOLANA_NETWORK": "localnet",
        "NEXT_PUBLIC_LOCAL_STREAMER_SIGNUP": "true",
        "NEXT_PUBLIC_SOLANA_RPC_URL": state["rpc"],
        "NEXT_PUBLIC_STREAMQUEST_PROGRAM_ID": state["program_id"],
        "NEXT_PUBLIC_REWARD_TOKEN_MINT": state["reward_mint"],
    }
    managed_names = {*values, "NEXT_PUBLIC_STREAM_ID"}
    lines = [line for line in previous.splitlines() if line.split("=", 1)[0] not in managed_names]
    lines.extend(f"{name}={value}" for name, value in values.items())
    env_path.write_text("\n".join(lines) + "\n")
    print("Real signed local login, development stream and frontend configuration ready.")


if __name__ == "__main__":
    main()
