"""Zero-dependency LlamaIndex-compatible node parser adapter for safechunk."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence

from .._splitter import Format, Target, chunk


@dataclass
class SimpleNode:
    """Fallback text node when llama-index-core is not installed."""

    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    id_: Optional[str] = None


def _make_node(text: str, metadata: dict[str, Any]) -> Any:
    try:
        from llama_index.core.schema import TextNode  # type: ignore[import-not-found]

        return TextNode(text=text, metadata=metadata)
    except ImportError:
        return SimpleNode(text=text, metadata=metadata)


def _extract_text(doc: Any) -> str:
    if hasattr(doc, "get_content") and callable(doc.get_content):
        return str(doc.get_content())
    if hasattr(doc, "text"):
        return str(doc.text)
    raise TypeError(f"Unsupported document object {type(doc).__name__}: expected .text or .get_content()")


class SafeChunkNodeParser:
    """LlamaIndex-compatible node parser backed by ``safechunk.chunk``.

    Produces ``llama_index.core.schema.TextNode`` when ``llama-index-core`` is
    installed, or lightweight ``SimpleNode`` instances otherwise.
    """

    def __init__(
        self,
        *,
        chunk_size: Optional[int] = None,
        chunk_overlap: int = 0,
        target: Optional[Target] = None,
        format: Format = "markdown",
        add_chunk_metadata: bool = True,
    ) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.target = target
        self.format = format
        self.add_chunk_metadata = add_chunk_metadata

    def split_text(self, text: str) -> list[str]:
        """Split raw text into structure-preserving chunks."""
        return chunk(
            text,
            max_size=self.chunk_size,
            target=self.target,
            format=self.format,
            overlap=self.chunk_overlap,
        )

    def get_nodes_from_documents(self, documents: Iterable[Any]) -> list[Any]:
        """Convert LlamaIndex-like Document objects into chunked TextNode objects."""
        nodes: list[Any] = []
        for doc in documents:
            base_meta = dict(getattr(doc, "metadata", {}) or {})
            parts = self.split_text(_extract_text(doc))
            total = len(parts)
            for idx, part in enumerate(parts):
                meta = dict(base_meta)
                if self.add_chunk_metadata:
                    meta["chunk_index"] = idx
                    meta["chunk_total"] = total
                nodes.append(_make_node(part, meta))
        return nodes

    def __call__(self, nodes: Sequence[Any]) -> list[Any]:
        """Support LlamaIndex IngestionPipeline transform protocol."""
        return self.get_nodes_from_documents(nodes)
