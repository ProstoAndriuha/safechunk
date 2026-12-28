# safechunk

Intelligent text chunking for Telegram, Discord, LangChain, LlamaIndex, and LLMs with Markdown, HTML, and Unicode grapheme safety. Zero runtime dependencies.

## Installation

```bash
pip install safechunk
```

## Command line

Read a UTF-8 document from standard input and write the chunks to standard output.

```sh
python -m safechunk --format markdown --target discord --json < notes.md
```

By default, a line containing `---` separates chunks. Use `--json` for a JSON
array that preserves embedded newlines and separator lines. The options
`--format`, `--target`, `--max-size` and `--overlap` match the library.
Run with `--help` for usage.

## Quick Start

```python
from safechunk import chunk

parts = chunk("<b>Hello world from chunks</b>", max_size=20, format="html")
# ['<b>Hello world</b>', '<b>from chunks</b>']

telegram_parts = chunk(long_message, target="telegram", format="markdown")
```

## Built-in Zero-Dependency Adapters

```python
from safechunk.adapters import (
    SafeChunkTextSplitter,       # LangChain compatible
    SafeChunkNodeParser,         # LlamaIndex compatible
    send_telegram_chunks_async,  # aiogram / python-telegram-bot
    send_discord_chunks_async,   # discord.py
)
```

## Options

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `max_size` | `int \| None` | `None` | Max chunk size in Unicode code points (overrides `target`) |
| `target` | `"telegram" \| "whatsapp" \| "discord" \| "llm" \| None` | `None` | Telegram and WhatsApp `4096`, Discord `2000`, LLM `4000` (default) |
| `format` | `"plain" \| "markdown" \| "html"` | `"plain"` | Markup-aware splitting mode |
| `overlap` | `int` | `0` | Code-point overlap between adjacent chunks |

## License

MIT
