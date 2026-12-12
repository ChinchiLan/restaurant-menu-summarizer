"""Read configuration without printing or modifying secrets."""

import os
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "pyproject.toml").is_file():
    # A wheel lives in site-packages; resolve local configuration from the launch directory.
    ROOT = Path.cwd()


class Settings(BaseModel):
    api_key: str = ""
    openai_api_key: str = ""
    model: str = "gpt-4o-mini"
    cache_path: str = str(ROOT / "python-cache.db")
    request_timeout: float = Field(default=90, gt=0)
    max_page_bytes: int = Field(default=2_000_000, gt=0)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @classmethod
    def load(cls) -> "Settings":
        values = {**dotenv_values(ROOT / ".env"), **os.environ}
        level = (values.get("LOG_LEVEL") or "info").upper()
        return cls(
            api_key=values.get("API_KEY") or "",
            openai_api_key=values.get("OPENAI_API_KEY") or "",
            model=values.get("OPENAI_MODEL") or "gpt-4o-mini",
            cache_path=values.get("PYTHON_CACHE_PATH") or str(ROOT / "python-cache.db"),
            request_timeout=values.get("REQUEST_TIMEOUT_SECONDS") or 90,
            max_page_bytes=values.get("MAX_PAGE_BYTES") or 2_000_000,
            log_level="WARNING" if level == "WARN" else level,
        )
