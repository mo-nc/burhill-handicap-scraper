"""Configuration settings for Burhill handicap scraper.

Loads environment variables (if present) and provides constants used by the
scraper, keeping credentials out of source code. Users can copy `.env.example`
to `.env` and fill real values.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

try:
   from dotenv import load_dotenv  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
   load_dotenv = None  # type: ignore


def _load_env() -> None:
   """Load .env file if python-dotenv available and file exists."""
   if load_dotenv is None:
      return
   # Search current working directory then project root
   for candidate in (Path.cwd() / ".env", Path(__file__).resolve().parents[2] / ".env"):
      if candidate.exists():
         load_dotenv(dotenv_path=candidate)  # type: ignore
         break


_load_env()


@dataclass(frozen=True)
class Settings:
   base_url: str = os.getenv("BURHILL_BASE_URL", "https://members.burhillgolf-club.co.uk")
   login_url: str = os.getenv("BURHILL_LOGIN_URL", "https://members.burhillgolf-club.co.uk/")
   handicap_url: str = os.getenv("BURHILL_HANDICAP_URL", "https://members.burhillgolf-club.co.uk/hcaplist.php")
   username: str = os.getenv("BURHILL_USERNAME", "YOUR_USERNAME")
   password: str = os.getenv("BURHILL_PASSWORD", "YOUR_PASSWORD")
   user_agent: str = os.getenv(
      "BURHILL_USER_AGENT",
      "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Safari/605.1.15",
   )
   request_timeout: int = int(os.getenv("BURHILL_TIMEOUT", "20"))


settings = Settings()

__all__ = ["settings", "Settings"]