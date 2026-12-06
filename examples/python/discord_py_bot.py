"""Example: Sending long Markdown code replies in a discord.py bot (2000-char limit)."""

from typing import Any

from safechunk.adapters import send_discord_chunks_async


async def send_long_reply(ctx: Any, markdown_text: str) -> None:
    """Drop-in helper for discord.py (`ctx.send` or `channel.send`)."""
    await send_discord_chunks_async(ctx.send, markdown_text, format="markdown")
