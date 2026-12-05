"""Settings loader. Values come from config/settings.yaml and environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    raw: dict[str, Any]

    @property
    def dry_run(self) -> bool:
        """Live calls need BOTH dry_run: false in YAML and ALLOW_LIVE_CALLS=yes in the environment."""
        yaml_live = not bool(self.raw.get("dry_run", True))
        env_live = os.getenv("ALLOW_LIVE_CALLS", "").strip().lower() == "yes"
        return not (yaml_live and env_live)

    def __getitem__(self, key: str) -> Any:
        return self.raw[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.raw.get(key, default)


def load_settings(path: str | Path | None = None) -> Settings:
    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
    except ImportError:  # python-dotenv is optional
        pass
    cfg_path = Path(path) if path else ROOT / "config" / "settings.yaml"
    with open(cfg_path, encoding="utf-8") as fh:
        return Settings(yaml.safe_load(fh))


def read_text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")
