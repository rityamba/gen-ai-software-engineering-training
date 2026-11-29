"""Configuration. The only module that reads environment variables."""

import os
from collections.abc import Mapping
from dataclasses import dataclass

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


@dataclass(frozen=True)
class Config:
    log_level: str = "INFO"


def load_config(env: Mapping[str, str] | None = None) -> Config:
    """Read the configuration; raise ValueError on an invalid value."""
    source = os.environ if env is None else env
    log_level = (source.get("LOG_LEVEL") or "INFO").upper()
    if log_level not in LOG_LEVELS:
        raise ValueError(f"LOG_LEVEL must be one of: {', '.join(LOG_LEVELS)}")
    return Config(log_level=log_level)
