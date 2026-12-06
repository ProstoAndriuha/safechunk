"""Ready-to-use zero-dependency adapters for LangChain, LlamaIndex, Telegram, and Discord."""

from .discord import chunk_discord, send_discord_chunks_async
from .langchain import SafeChunkTextSplitter, SimpleDocument
from .llamaindex import SafeChunkNodeParser, SimpleNode
from .telegram import chunk_telegram, send_telegram_chunks, send_telegram_chunks_async

__all__ = [
    "SafeChunkNodeParser",
    "SafeChunkTextSplitter",
    "SimpleDocument",
    "SimpleNode",
    "chunk_discord",
    "chunk_telegram",
    "send_discord_chunks_async",
    "send_telegram_chunks",
    "send_telegram_chunks_async",
]
