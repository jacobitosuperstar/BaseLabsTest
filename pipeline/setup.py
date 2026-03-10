"""
Pipeline setup: called once after all routes are registered.
Reads config.toml and wraps each route's endpoint with the configured
pre-checks and wrappers.
"""

import functools
import tomllib
from pathlib import Path

from fastapi import FastAPI
from fastapi.routing import APIRoute

from pipeline.pre_checks import PRE_CHECKS
from pipeline.wrappers import WRAPPERS

_CONFIG_PATH = Path(__file__).parent.parent / "config.toml"


def setup_pipeline(app: FastAPI) -> None:
    with open(_CONFIG_PATH, "rb") as f:
        config = tomllib.load(f)

    pipeline_cfg = config.get("pipeline", {})
    base_wrappers: list[str] = pipeline_cfg.get("wrappers", [])
    global_pre_checks: list[str] = pipeline_cfg.get("global_pre_checks", [])
    excluded_paths: set[str] = set(pipeline_cfg.get("excluded_paths", []))
    endpoint_pre_checks: dict[str, list[str]] = pipeline_cfg.get("pre_checks", {})

    global_check_fns = [PRE_CHECKS[name] for name in global_pre_checks]

    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        if route.path in excluded_paths:
            continue

        extra_checks = endpoint_pre_checks.get(route.path, [])
        all_checks = global_check_fns + [PRE_CHECKS[name] for name in extra_checks]
        original = route.endpoint

        @functools.wraps(original)
        async def composed(
            *args,
            _checks=all_checks,
            _orig=original,
            **kwargs,
        ):
            for check in _checks:
                await check(**kwargs)
            return await _orig(*args, **kwargs)

        wrapped = composed
        for wrapper_name in base_wrappers:
            wrapped = WRAPPERS[wrapper_name](wrapped)

        route.endpoint = wrapped
        route.dependant.call = wrapped
