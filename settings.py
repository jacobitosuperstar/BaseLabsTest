"""
Application settings loaded from config.toml.
"""

import tomllib
from pathlib import Path

_CONFIG_PATH = Path(__file__).parent / "config.toml"

with open(_CONFIG_PATH, "rb") as _f:
    _config = tomllib.load(_f)


class Settings:
    project_name: str = _config["app"]["project_name"]
    secret_key: str = _config["app"]["secret_key"]
    algorithm: str = _config["app"]["algorithm"]
    access_token_expiration: int = _config["app"]["access_token_expiration"]
    debug: bool = _config["app"]["debug"]
    cors_origins: list[str] = _config["app"]["cors_origins"]
    database_url: str = _config["database"]["url"]

    # Server
    host: str = _config["server"]["host"]
    port: int = _config["server"]["port"]
    reload: bool = _config["server"]["reload"]


settings = Settings()
