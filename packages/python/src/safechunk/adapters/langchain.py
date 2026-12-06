"""Zero-dependency LangChain-compatible text splitter adapter for safechunk."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence

from .._splitter import Format, Target, chunk


@dataclass
class SimpleDocument:
    """Fallback document container when langchain_core is not installed."""

    page_content: str
    metadata: dict[str, Any] = field(default_factory=dict)


def _make_document(
    page_content: str,
    metadata: dict[str, Any],
    doc_cls: Optional[type[Any]] = None,
) -> Any:
    if doc_cls is not None:
        return doc_cls(page_content=page_content, metadata=metadata)
    try:
        from langchain_core.documents import Document  # type: ignore[import-not-found]

        return Document(page_content=page_content, metadata=metadata)
    except ImportError:
        return SimpleDocument(page_content=page_content, metadata=metadata)


class SafeChunkTextSplitter:
    """LangChain-compatible splitter backed by ``safechunk.chunk``.

    Works out of the box with zero runtime dependencies. If ``langchain-core``
    is installed, ``create_documents`` returns ``langchain_core.documents.Document``
    instances; ``split_documents`` preserves the input document class.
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
        """Split a single text string into structure-preserving chunks."""
        return chunk(
            text,
            max_size=self.chunk_size,
            target=self.target,
            format=self.format,
            overlap=self.chunk_overlap,
        )

    def create_documents(
        self,
        texts: Sequence[str],
        metadatas: Optional[Sequence[dict[str, Any]]] = None,
    ) -> list[Any]:
        """Split multiple texts into Document objects with preserved metadata."""
        if metadatas is not None and len(metadatas) != len(texts):
            raise ValueError("metadatas must have the same length as texts")

        docs: list[Any] = []
        for idx, text in enumerate(texts):
            base_meta = dict(metadatas[idx]) if metadatas is not None else {}
            parts = self.split_text(text)
            total = len(parts)
            for chunk_idx, part in enumerate(parts):
                meta = dict(base_meta)
                if self.add_chunk_metadata:
                    meta["chunk_index"] = chunk_idx
                    meta["chunk_total"] = total
                docs.append(_make_document(part, meta))
        return docs

    def split_documents(self, documents: Iterable[Any]) -> list[Any]:
        """Split an iterable of LangChain-like Document objects."""
        out: list[Any] = []
        for doc in documents:
            doc_cls = type(doc)
            base_meta = dict(getattr(doc, "metadata", {}) or {})
            content = getattr(doc, "page_content")
            parts = self.split_text(content)
            total = len(parts)
            for chunk_idx, part in enumerate(parts):
                meta = dict(base_meta)
                if self.add_chunk_metadata:
                    meta["chunk_index"] = chunk_idx
                    meta["chunk_total"] = total
                out.append(_make_document(part, meta, doc_cls=doc_cls))
        return out
