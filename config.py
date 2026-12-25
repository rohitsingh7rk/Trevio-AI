"""Configuration shared by the API and MCP subprocesses."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def env(name: str, default: str = "") -> str:
    value = os.getenv(name, default).strip()
    return "" if value.startswith("your_") else value


def demo_mode() -> bool:
    mode = env("TREVIO_MODE", "auto").lower()
    if mode not in {"auto", "demo", "live"}:
        raise ValueError("TREVIO_MODE must be auto, demo or live.")
    return mode == "demo" or (mode == "auto" and not env("GROQ_API_KEY"))
