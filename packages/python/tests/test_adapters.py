import asyncio
from dataclasses import dataclass, field
from typing import Any

import pytest

from safechunk.adapters import (
    SafeChunkNodeParser,
    SafeChunkTextSplitter,
    SimpleDocument,
    SimpleNode,
    chunk_discord,
    chunk_telegram,
    send_discord_chunks_async,
    send_telegram_chunks,
    send_telegram_chunks_async,
)


@dataclass
class _CustomDoc:
    page_content: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class _LlamaLikeDoc:
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


def test_langchain_splitter_create_and_split_documents() -> None:
    splitter = SafeChunkTextSplitter(chunk_size=20, format="html")
    docs = splitter.create_documents(
        ["<b>Hello world from chunks</b>"],
        metadatas=[{"source": "guide.html"}],
    )
    assert len(docs) == 2
    assert isinstance(docs[0], SimpleDocument)
    assert [d.page_content for d in docs] == ["<b>Hello world</b>", "<b>from chunks</b>"]
    assert docs[0].metadata == {"source": "guide.html", "chunk_index": 0, "chunk_total": 2}
    assert docs[1].metadata == {"source": "guide.html", "chunk_index": 1, "chunk_total": 2}

    custom = [_CustomDoc(page_content="alpha beta gamma delta", metadata={"id": 1})]
    split_custom = SafeChunkTextSplitter(chunk_size=12, format="plain").split_documents(custom)
    assert all(isinstance(d, _CustomDoc) for d in split_custom)
    assert [d.page_content for d in split_custom] == ["alpha beta", "gamma delta"]
    assert split_custom[0].metadata["id"] == 1


def test_langchain_splitter_metadata_length_mismatch() -> None:
    splitter = SafeChunkTextSplitter(chunk_size=20)
    with pytest.raises(ValueError):
        splitter.create_documents(["a", "b"], metadatas=[{"x": 1}])


def test_llamaindex_node_parser() -> None:
    parser = SafeChunkNodeParser(chunk_size=25, format="markdown")
    docs = [_LlamaLikeDoc(text="```py\n    x = 1\n    y = 2\n```", metadata={"file": "app.py"})]
    nodes = parser(docs)
    assert len(nodes) == 2
    assert isinstance(nodes[0], SimpleNode)
    assert [n.text for n in nodes] == ["```py\n    x = 1\n```", "```py\n    y = 2\n```"]
    assert nodes[0].metadata == {"file": "app.py", "chunk_index": 0, "chunk_total": 2}


def test_telegram_helpers_sync_and_async() -> None:
    parts = chunk_telegram("<b>Hello world from chunks</b>", max_size=20)
    assert parts == ["<b>Hello world</b>", "<b>from chunks</b>"]

    sent_sync: list[tuple[str, dict[str, Any]]] = []
    res_sync = send_telegram_chunks(
        lambda msg, **kw: sent_sync.append((msg, kw)) or len(msg),
        "<b>Hello world from chunks</b>",
        max_size=20,
        parse_mode="HTML",
    )
    assert res_sync == [18, 18]
    assert sent_sync == [
        ("<b>Hello world</b>", {"parse_mode": "HTML"}),
        ("<b>from chunks</b>", {"parse_mode": "HTML"}),
    ]

    sent_async: list[str] = []

    async def fake_answer(msg: str, parse_mode: str = "HTML") -> str:
        sent_async.append(f"{parse_mode}:{msg}")
        return msg

    res_async = asyncio.run(
        send_telegram_chunks_async(fake_answer, "<b>Hello world from chunks</b>", max_size=20, parse_mode="HTML")
    )
    assert res_async == ["<b>Hello world</b>", "<b>from chunks</b>"]
    assert sent_async == ["HTML:<b>Hello world</b>", "HTML:<b>from chunks</b>"]


def test_discord_helpers() -> None:
    code = "```py\n    x = 1\n    y = 2\n```"
    assert chunk_discord(code, max_size=25) == ["```py\n    x = 1\n```", "```py\n    y = 2\n```"]

    sent: list[str] = []

    async def fake_send(msg: str) -> str:
        sent.append(msg)
        return msg

    res = asyncio.run(send_discord_chunks_async(fake_send, code, max_size=25))
    assert res == ["```py\n    x = 1\n```", "```py\n    y = 2\n```"]
    assert sent == res
