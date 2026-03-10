"""
Wrapper functions: standard decorators applied to the full endpoint pipeline.
"""

import functools
import logging
import time

from fastapi import HTTPException

logger = logging.getLogger("portal")


def log_requests(func):
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        start = time.monotonic()
        try:
            result = await func(*args, **kwargs)
            elapsed = time.monotonic() - start
            logger.info(f"{func.__name__} completed in {elapsed:.3f}s")
            return result
        except HTTPException as e:
            elapsed = time.monotonic() - start
            logger.warning(
                f"{func.__name__} failed with {e.status_code} in {elapsed:.3f}s"
            )
            raise
        except Exception as e:
            elapsed = time.monotonic() - start
            logger.error(f"{func.__name__} error: {e} in {elapsed:.3f}s")
            raise HTTPException(status_code=500, detail="Internal server error.")

    return wrapper


WRAPPERS: dict = {
    "log_requests": log_requests,
}
