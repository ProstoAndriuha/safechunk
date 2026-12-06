"""Example: Using safechunk with LlamaIndex for code-block-safe node parsing."""

from dataclasses import dataclass, field
from typing import Any

from safechunk.adapters import SafeChunkNodeParser


@dataclass
class Doc:
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


parser = SafeChunkNodeParser(chunk_size=120, chunk_overlap=20, format="markdown")
nodes = parser.get_nodes_from_documents(
    [
        Doc(
            text="```python\ndef add(a, b):\n    return a + b\n\ndef mul(a, b):\n    return a * b\n```",
            metadata={"file": "math_utils.py"},
        )
    ]
)

for node in nodes:
    print(node.metadata, "->", repr(node.text))
