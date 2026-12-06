"""Discord bot helpers for discord.py, nextcord, disnake, and hikari."""

from __future__ import annotations

from typing import Any, Awaitable, Callable, TypeVar

from .._splitter import TARGET_LIMITS, Format, chunk

T = TypeVar("T")


def chunk_discord(
    text: str,
    *,
    format: Format = "markdown",
    max_size: int = TARGET_LIMITS["discord"],
    overlap: int = 0,
) -> list[str]:
    """Split text safely for Discord's 2000-character limit preserving fenced code blocks."""
    return chunk(text, max_size=max_size, target="discord", format=format, overlap=overlap)


async def send_discord_chunks_async(
    send_fn: Callable[..., Awaitable[T]],
    text: str,
    *,
    format: Format = "markdown",
    max_size: int = TARGET_LIMITS["discord"],
    overlap: int = 0,
    **send_kwargs: Any,
) -> list[T]:
    """Asynchronously send chunked text via ``ctx.send``, ``channel.send``, or webhooks."""
    results: list[T] = []
    for part in chunk_discord(text, format=format, max_size=max_size, overlap=overlap):
        results.append(await send_fn(part, **send_kwargs))
    return results
