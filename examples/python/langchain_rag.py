"""Example: Using safechunk with LangChain for Markdown-safe RAG chunking."""

from safechunk.adapters import SafeChunkTextSplitter

markdown_doc = """# API Guide

Use the client below:

```python
def fetch_items(client, limit=50):
    return client.get("/items", params={"limit": limit})
```

Always handle pagination cleanly.
"""

splitter = SafeChunkTextSplitter(chunk_size=120, chunk_overlap=20, format="markdown")
docs = splitter.create_documents([markdown_doc], metadatas=[{"source": "api-guide.md"}])

for doc in docs:
    print(doc.metadata, "->", repr(doc.page_content))
