"""Retry helpers for transient network failures."""
import asyncio
from typing import Awaitable, Callable, TypeVar
from aiohttp import ClientConnectionError
from src.utils.logger import get_logger

logger = get_logger(__name__)

T = TypeVar("T")

# Backoff schedule in seconds. Covers ~2.5 minutes of transient DNS/network blips
# (common on WSL2 and behind flaky corporate resolvers) before giving up.
DEFAULT_BACKOFF = (15, 45, 90)


async def retry_on_connection_error(
    coro_factory: Callable[[], Awaitable[T]],
    *,
    description: str,
    backoff: tuple = DEFAULT_BACKOFF,
) -> T:
    """
    Call an async factory, retrying on aiohttp ClientConnectionError (DNS, reset, etc.).

    The factory must be callable because a coroutine can only be awaited once; each
    retry attempt re-invokes the factory to build a fresh awaitable.

    Non-connection errors (e.g. SlackApiError) propagate immediately.
    """
    attempts = len(backoff) + 1
    for attempt in range(attempts):
        try:
            return await coro_factory()
        except ClientConnectionError as e:
            if attempt == attempts - 1:
                logger.error(
                    f"{description}: connection error after {attempts} attempts, giving up: {e}"
                )
                raise
            delay = backoff[attempt]
            logger.warning(
                f"{description}: connection error on attempt {attempt + 1}/{attempts} ({e}), "
                f"retrying in {delay}s"
            )
            await asyncio.sleep(delay)
