"""Telegram bot helpers for aiogram, python-telegram-bot, and pyTelegramBotAPI."""

from __future__ import annotations

from typing import Any, Awaitable, Callable, TypeVar

from .._splitter import TARGET_LIMITS, Format, chunk

T = TypeVar("T")


def chunk_telegram(
    text: str,
    *,
    format: Format = "html",
    max_size: int = TARGET_LIMITS["telegram"],
    overlap: int = 0,
) -> list[str]:
    """Split text safely for Telegram's 4096-character limit (HTML or Markdown)."""
    return chunk(text, max_size=max_size, target="telegram", format=format, overlap=overlap)


def send_telegram_chunks(
    send_fn: Callable[..., T],
    text: str,
    *,
    format: Format = "html",
    max_size: int = TARGET_LIMITS["telegram"],
    overlap: int = 0,
    **send_kwargs: Any,
) -> list[T]:
    """Synchronously send chunked text via any callable (e.g. ``bot.send_message``)."""
    results: list[T] = []
    for part in chunk_telegram(text, format=format, max_size=max_size, overlap=overlap):
        results.append(send_fn(part, **send_kwargs))
    return results


async def send_telegram_chunks_async(
    send_fn: Callable[..., Awaitable[T]],
    text: str,
    *,
    format: Format = "html",
    max_size: int = TARGET_LIMITS["telegram"],
    overlap: int = 0,
    **send_kwargs: Any,
) -> list[T]:
    """Asynchronously send chunked text via ``aiogram`` or ``python-telegram-bot``."""
    results: list[T] = []
    for part in chunk_telegram(text, format=format, max_size=max_size, overlap=overlap):
        results.append(await send_fn(part, **send_kwargs))
    return results
