from pathlib import Path

from epoch_service.config import Config, load_config


def test_defaults_from_config_file() -> None:
    assert load_config(env={}) == Config(
        host="0.0.0.0", port=8081, epoch_path="/epoch", health_path="/health"
    )


def test_env_overrides_file() -> None:
    config = load_config(env={"EPOCH_SERVICE_PORT": "9000", "EPOCH_SERVICE_EPOCH_PATH": "/e"})
    assert config.port == 9000
    assert config.epoch_path == "/e"


def test_alternate_config_file(tmp_path: Path) -> None:
    path = tmp_path / "custom.yaml"
    path.write_text("server: {host: 127.0.0.1, port: 7000}\nendpoints: {epoch: /x, health: /h}\n")
    assert load_config(env={"EPOCH_SERVICE_CONFIG": str(path)}) == Config(
        host="127.0.0.1", port=7000, epoch_path="/x", health_path="/h"
    )
