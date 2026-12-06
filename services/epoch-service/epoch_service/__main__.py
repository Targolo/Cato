"""Entry point: python -m epoch_service"""

import uvicorn

from epoch_service.app import create_app
from epoch_service.config import load_config


def main() -> None:
    config = load_config()
    uvicorn.run(create_app(config), host=config.host, port=config.port)


if __name__ == "__main__":
    main()
