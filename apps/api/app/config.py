from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from solders.pubkey import Pubkey

NATIVE_SOL_MINT = "So11111111111111111111111111111111111111112"


def reward_decimals(mint: str) -> Literal[6, 9]:
    return 9 if mint == NATIVE_SOL_MINT else 6


class Settings(BaseSettings):
    database_url: str
    solana_rpc_url: str = "http://127.0.0.1:8899"
    solana_cluster: Literal["localnet", "devnet"] = "localnet"
    program_id: str = "DVJ2q2uu2c6mDAsDnXhQC3NxJ6ixUxQPP4RbkbHgLg6r"
    reward_mint: str
    coordinator_wallet: str | None = None
    verifier_wallet: str | None = None
    evidence_storage_dir: str = "./var/private-evidence"
    tesseract_binary: str = "tesseract"
    tesseract_data_dir: str | None = None
    ocr_language: str = "eng"
    ffmpeg_binary: str = "ffmpeg"
    ffprobe_binary: str = "ffprobe"
    max_evidence_image_bytes: int = Field(default=10 * 1024 * 1024, gt=0, le=10 * 1024 * 1024)
    max_evidence_video_bytes: int = Field(default=50 * 1024 * 1024, gt=0, le=50 * 1024 * 1024)
    max_evidence_video_seconds: int = Field(default=120, gt=0, le=120)
    auth_domain: str = "localhost"
    web_origin: str = "http://localhost:3000"
    cookie_secure: bool = False
    session_cookie: Literal["sq_session", "sq_devnet_sol_session"] = "sq_session"
    local_streamer_signup: bool = False
    model_config = SettingsConfigDict(env_prefix="STREAMQUEST_", extra="ignore")

    @property
    def reward_asset(self) -> Literal["SQUSD", "SOL"]:
        return "SOL" if self.reward_mint == NATIVE_SOL_MINT else "SQUSD"

    @field_validator("program_id", "reward_mint", "coordinator_wallet", "verifier_wallet")
    @classmethod
    def public_keys(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                Pubkey.from_string(value)
            except ValueError as exc:
                raise ValueError("A valid public Solana address is required") from exc
        return value

    @model_validator(mode="after")
    def allowed_network(self) -> "Settings":
        rpc_url = urlsplit(self.solana_rpc_url)
        if self.solana_cluster == "localnet":
            if rpc_url.scheme != "http" or rpc_url.hostname not in (
                "localhost",
                "127.0.0.1",
                "::1",
            ):
                raise ValueError("Localnet RPC must use loopback HTTP")
        elif rpc_url.scheme != "https" or not rpc_url.hostname:
            raise ValueError("Devnet RPC requires HTTPS; genesis is verified at startup")
        if self.local_streamer_signup and self.solana_cluster != "localnet":
            raise ValueError("Streamer self-registration is available only on localnet")
        if self.session_cookie == "sq_devnet_sol_session" and (
            self.solana_cluster != "devnet" or self.reward_asset != "SOL"
        ):
            raise ValueError("The SOL Devnet session cookie is reserved for the SOL Devnet API")
        origin = urlsplit(self.web_origin)
        if (
            origin.scheme not in ("http", "https")
            or not origin.netloc
            or origin.path not in ("", "/")
        ):
            raise ValueError("Web origin must be an explicit HTTP(S) origin")
        if origin.scheme == "https" and not self.cookie_secure:
            raise ValueError("HTTPS web origins require secure session cookies")
        if rpc_url.username or rpc_url.password:
            raise ValueError("Do not embed credentials in the RPC URL")
        return self
