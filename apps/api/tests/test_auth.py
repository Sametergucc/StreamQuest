import base58
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from nacl.signing import SigningKey

from app.auth import wallet_bytes
from app.config import Settings
from app.main import create_app


def test_wallet_validation():
    wallet = base58.b58encode(bytes(SigningKey.generate().verify_key)).decode()
    assert len(wallet_bytes(wallet)) == 32
    with pytest.raises(HTTPException):
        wallet_bytes("not-a-wallet")


def test_cors_allows_only_configured_origin_with_credentials():
    app = create_app(
        Settings(
            database_url="postgresql+psycopg://test:test@127.0.0.1:1/unused",
            reward_mint="11111111111111111111111111111111",
            web_origin="http://localhost:3000",
        )
    )
    with TestClient(app) as client:
        allowed = client.options(
            "/api/v1/auth/challenge",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert allowed.status_code == 200
        assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert allowed.headers["access-control-allow-credentials"] == "true"

        rejected = client.options(
            "/api/v1/auth/challenge",
            headers={
                "Origin": "http://evil.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert "access-control-allow-origin" not in rejected.headers
