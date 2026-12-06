"""Service configuration: a YAML file, with environment variables taking precedence."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


@dataclass(frozen=True)
class Config:
    host: str
    port: int
    epoch_path: str
    health_path: str


def load_config(env: Mapping[str, str] = os.environ) -> Config:
    path = Path(env.get("EPOCH_SERVICE_CONFIG", DEFAULT_CONFIG_PATH))
    with path.open() as f:
        data = yaml.safe_load(f)

    return Config(
        host=env.get("EPOCH_SERVICE_HOST", data["server"]["host"]),
        port=int(env.get("EPOCH_SERVICE_PORT", data["server"]["port"])),
        epoch_path=env.get("EPOCH_SERVICE_EPOCH_PATH", data["endpoints"]["epoch"]),
        health_path=env.get("EPOCH_SERVICE_HEALTH_PATH", data["endpoints"]["health"]),
    )
