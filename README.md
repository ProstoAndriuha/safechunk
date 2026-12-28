# safechunk

[![PyPI](https://img.shields.io/pypi/v/safechunk)](https://pypi.org/project/safechunk/)
[![npm](https://img.shields.io/npm/v/safechunk)](https://www.npmjs.com/package/safechunk)
[![CI](https://github.com/ProstoAndriuha/safechunk/actions/workflows/ci.yml/badge.svg)](https://github.com/ProstoAndriuha/safechunk/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)

Intelligent, **zero-dependency** text chunking for **Telegram**, **Discord**, **LangChain**, **LlamaIndex**, and **LLMs** with identical behavior in **Python** and **TypeScript**.

```bash
pip install safechunk   # Python >= 3.9
npm install safechunk   # TypeScript / JavaScript (ESM + CJS)
```

```python
from safechunk import chunk

parts = chunk("<b>Hello world from chunks</b>", max_size=20, format="html")
# ['<b>Hello world</b>', '<b>from chunks</b>']
```

```ts
import { chunk } from "safechunk";

const parts = chunk("<b>Hello world from chunks</b>", { maxSize: 20, format: "html" });
// ['<b>Hello world</b>', '<b>from chunks</b>']
```

## Command line

Read a UTF-8 document from standard input and write the chunks to standard output.

```sh
python -m safechunk --format markdown --target discord --json < notes.md
npx safechunk --format html --max-size 2000 --overlap 80 < report.html
```

By default, a line containing `---` separates chunks. Use `--json` for a JSON
array that preserves embedded newlines and separator lines. The options
`--format`, `--target`, `--max-size` and `--overlap` match the library.
Run with `--help` for usage.

## Features

- **Zero runtime dependencies** — standard library only in both Python and TypeScript.
- **100% cross-language parity** — both packages pass the same shared JSON fixture suite in [`fixtures/`](./fixtures).
- **Markup-safe splitting** — auto-closes and reopens Markdown fenced code blocks (` ``` `, `~~~`) and nested HTML tags (`<b>`, `<i>`, `<code>`, `<pre>`, `<a href="...">`, etc.) without breaking entities or attributes.
- **Unicode-safe** — counts length in Unicode code points and never splits CRLF pairs, surrogate pairs, ZWJ emoji (`👨‍👩‍👧‍👦`), flags (`🇺🇦`), skin tones, or combining marks.
- **Built-in presets** — `telegram` and `whatsapp` (`4096` each), `discord` (`2000`), and `llm` (`4000`, default).
- **Drop-in adapters** — zero-dependency adapters for **LangChain**, **LlamaIndex**, **Telegram** (`aiogram`, `python-telegram-bot`, `grammY`, `Telegraf`), and **Discord** (`discord.py`, `discord.js`).

## Built-in Adapters

### LangChain / LangChain.js

```python
from safechunk.adapters import SafeChunkTextSplitter

splitter = SafeChunkTextSplitter(chunk_size=1000, chunk_overlap=100, format="markdown")
docs = splitter.create_documents([markdown_text], metadatas=[{"source": "docs.md"}])
```

```ts
import { SafeChunkTextSplitter } from "safechunk/adapters";

const splitter = new SafeChunkTextSplitter({ chunkSize: 1000, chunkOverlap: 100, format: "markdown" });
const docs = splitter.createDocuments([markdownText], [{ source: "docs.md" }]);
```

### LlamaIndex / LlamaIndex.TS

```python
from safechunk.adapters import SafeChunkNodeParser

parser = SafeChunkNodeParser(chunk_size=1000, chunk_overlap=100, format="markdown")
nodes = parser.get_nodes_from_documents(documents)
```

```ts
import { SafeChunkNodeParser } from "safechunk/adapters";

const parser = new SafeChunkNodeParser({ chunkSize: 1000, chunkOverlap: 100, format: "markdown" });
const nodes = parser.getNodesFromDocuments(documents);
```

### Telegram & Discord Bots

```python
from safechunk.adapters import send_telegram_chunks_async, send_discord_chunks_async

await send_telegram_chunks_async(message.answer, html_report, format="html", parse_mode="HTML")
await send_discord_chunks_async(ctx.send, markdown_report, format="markdown")
```

```ts
import { sendTelegramChunks, sendDiscordChunks } from "safechunk/adapters";

await sendTelegramChunks((part) => ctx.reply(part, { parse_mode: "HTML" }), htmlReport);
await sendDiscordChunks((part) => channel.send(part), markdownReport);
```

More runnable examples live in [`examples/`](./examples).

## Options

| Option (Python / TS) | Type | Default | Description |
| --- | --- | --- | --- |
| `max_size` / `maxSize` | `int` / `number` | `None` / `undefined` | Max chunk length in Unicode code points (overrides `target`) |
| `target` | `"telegram" \| "whatsapp" \| "discord" \| "llm"` | `None` / `undefined` | Telegram and WhatsApp `4096`, Discord `2000`, LLM `4000` (default) |
| `format` | `"plain" \| "markdown" \| "html"` | `"plain"` | Markup-aware splitting mode |
| `overlap` | `int` / `number` | `0` | Maximum content overlap in the selected units |
| `length_fn` / `lengthFn` | function | Unicode code points | Measure a string in tokens, bytes or other units |

### Custom budgets

Supply a synchronous function that returns a non-negative integer. For a token
budget, pass your tokenizer's count function, for example
`length_fn=lambda s: len(encoder.encode(s))` in Python. The library adds no
tokenizer dependency. For a UTF-8 byte budget, these calls both return
`["甲乙", "丙丁"]`.

```python
chunk("甲乙丙丁", max_size=6, length_fn=lambda s: len(s.encode("utf-8")))
```

```ts
const encoder = new TextEncoder();
chunk("甲乙丙丁", { maxSize: 6, lengthFn: s => encoder.encode(s).length });
```

The counter measures each complete chunk, including inserted tags and fences.
Use the same unit for overlap. An indivisible grapheme or markup unit can still
exceed a very small budget.

## Breakpoint Priority

1. Paragraph break (`\n\n` / `\r\n\r\n`)
2. Line break (`\n` / `\r\n`, preserving code indentation inside fences and `<pre>`/`<code>`)
3. Sentence boundary (`. `, `! `, `? `)
4. Word boundary (space / tab)
5. Grapheme-safe hard cut

## Throughput benchmark

Run from the repository root with Python 3.9+ and Node.js 18+. Rebuild after
changing the TypeScript source.

```sh
(cd packages/typescript && npm ci && npm run build)
python3 benchmarks/throughput.py
```

The [driver](benchmarks/throughput.py) generates two 1 MB (1,000,000 UTF-8 bytes)
documents with English, Chinese and emoji, using fenced code in Markdown and
nested tags and entities in HTML. Both implementations receive the same bytes,
with a limit of 4,000 code points and no overlap. The driver compares the final
chunk arrays and exits with an error if they differ.

Example baseline on macOS arm64, revision `4b8f988`. Each cell reports input MB/s
from the median of three calls to `chunk` after one warm-up. Timings exclude
startup, input generation, I/O and comparison. Results depend on hardware,
runtime and document structure.

| Format | Chunks | Python 3.12.13 | TypeScript (Node.js 24.14.1) |
| --- | ---: | ---: | ---: |
| Markdown | 217 | 0.309 | 4.813 |
| HTML | 209 | 0.271 | 4.640 |

## Packages & Links

- **PyPI:** https://pypi.org/project/safechunk/
- **npm:** https://www.npmjs.com/package/safechunk
- **Specification:** [`SPEC.md`](./SPEC.md)
- **Shared Fixtures:** [`fixtures/`](./fixtures)
- **Contributing:** [`CONTRIBUTING.md`](./CONTRIBUTING.md)

## License

MIT
