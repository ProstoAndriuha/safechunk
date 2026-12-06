"""Example: Sending long HTML replies in an aiogram v3 Telegram bot without breaking tags."""

from typing import Any

from safechunk.adapters import send_telegram_chunks_async


async def reply_long_html(message: Any, html_report: str) -> None:
    """Drop-in handler helper for aiogram v3 (`message: aiogram.types.Message`)."""
    await send_telegram_chunks_async(
        message.answer,
        html_report,
        format="html",
        parse_mode="HTML",
    )
