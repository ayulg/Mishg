import base64
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")  # one backend-root environment file


def _load_key(name: str) -> bytes:
    raw = os.environ.get(name, "")
    if not raw:
        raise RuntimeError(
            f"{name} is not set. Run `python -m security.scripts.gen_keys` and "
            "put the output in the backend-root .env"
        )
    key = base64.urlsafe_b64decode(raw.encode())
    if len(key) != 32:
        raise RuntimeError(f"{name} must decode to exactly 32 bytes (256 bits).")
    return key


@dataclass(frozen=True)
class Settings:
    master_key: bytes
    identity_key: bytes
    jwt_secret: bytes
    database_path: str
    upload_dir: str
    allowed_origins: list


def get_allowed_origins() -> list:
    """Needs no secret keys, so it is safe to call when the app is created."""
    origins = os.environ.get(
        "CORS_ORIGINS",
        os.environ.get("ALLOWED_ORIGINS",
        "http://localhost:3000,http://localhost:5173,http://127.0.0.1:5500",
        ),
    )
    return [o.strip() for o in origins.split(",") if o.strip()]


def get_settings() -> Settings:
    master = _load_key("MASTER_KEY")
    identity = _load_key("IDENTITY_KEY")
    jwt_secret = _load_key("JWT_SECRET")
    if len({master, identity, jwt_secret}) != 3:
        raise RuntimeError("MASTER_KEY, IDENTITY_KEY and JWT_SECRET must all be different.")
    return Settings(
        master_key=master,
        identity_key=identity,
        jwt_secret=jwt_secret,
        database_path=(os.environ.get("DATABASE_PATH") or os.environ.get("MISHIG_DB")
                   or str(BASE_DIR / "mishig_demo.db")),
        upload_dir=os.environ.get("UPLOAD_DIR", str(BASE_DIR / "uploads")),
        allowed_origins=get_allowed_origins(),
    )
