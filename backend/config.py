"""
Backend configuration loaded from backend/.env.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH)


def _csv(value: str, default: list[str]) -> list[str]:
    items = [item.strip() for item in value.split(",") if item.strip()]
    return items or default


def _extensions(value: str, default: set[str]) -> set[str]:
    extensions = set()
    for item in value.split(","):
        item = item.strip().lower()
        if not item:
            continue
        extensions.add(item if item.startswith(".") else f".{item}")
    return extensions or default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    app_title: str = os.getenv("APP_TITLE", "Aadhaar Fraud Detection API")
    app_description: str = os.getenv(
        "APP_DESCRIPTION",
        "Multi-layer Aadhaar verification: OCR + Regex + Groq LLM + CV fraud scoring",
    )
    app_version: str = os.getenv("APP_VERSION", "2.0.0")

    frontend_urls: list[str] = None
    allowed_extensions: set[str] = None
    max_file_size_mb: int = _int("MAX_FILE_SIZE_MB", 10)

    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_api_url: str = os.getenv(
        "GROQ_API_URL",
        "https://api.groq.com/openai/v1/chat/completions",
    )
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    groq_timeout_seconds: float = _float("GROQ_TIMEOUT_SECONDS", 30.0)
    groq_temperature: float = _float("GROQ_TEMPERATURE", 0.1)
    groq_max_tokens: int = _int("GROQ_MAX_TOKENS", 512)

    tesseract_langs: list[str] = None
    tesseract_list_timeout_seconds: int = _int("TESSERACT_LIST_TIMEOUT_SECONDS", 10)

    face_cascade_cache_path: str = os.getenv(
        "FACE_CASCADE_CACHE_PATH",
        "/tmp/haarcascade_frontalface_default.xml",
    )
    face_cascade_url: str = os.getenv(
        "FACE_CASCADE_URL",
        "https://raw.githubusercontent.com/opencv/opencv/master/data/haarcascades/haarcascade_frontalface_default.xml",
    )
    fraud_threshold: float = _float("FRAUD_THRESHOLD", 0.55)

    def __post_init__(self):
        object.__setattr__(
            self,
            "frontend_urls",
            _csv(os.getenv("FRONTEND_URLS", os.getenv("FRONTEND_URL", "*")), ["*"]),
        )
        object.__setattr__(
            self,
            "allowed_extensions",
            _extensions(
                os.getenv("ALLOWED_EXTENSIONS", ".jpg,.jpeg,.png,.webp,.bmp,.tiff"),
                {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"},
            ),
        )
        object.__setattr__(
            self,
            "tesseract_langs",
            _csv(
                os.getenv("TESSERACT_LANGS", "eng,hin,mar,guj,mal,tam,tel,kan,ben,pan"),
                ["eng", "hin", "mar", "guj", "mal", "tam", "tel", "kan", "ben", "pan"],
            ),
        )


settings = Settings()
