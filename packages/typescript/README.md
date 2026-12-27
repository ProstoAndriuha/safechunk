# safechunk

Intelligent text chunking for Telegram, Discord, LangChain.js, LlamaIndex.TS, and LLMs with Markdown, HTML, and Unicode grapheme safety. Zero runtime dependencies.

## Installation

```bash
npm install safechunk
```

## Quick Start

```ts
import { chunk } from "safechunk";

const parts = chunk("<b>Hello world from chunks</b>", {
  maxSize: 20,
  format: "html",
});
// ['<b>Hello world</b>', '<b>from chunks</b>']

const telegramParts = chunk(longMessage, {
  target: "telegram",
  format: "markdown",
});
```

## Built-in Zero-Dependency Adapters

```ts
import {
  SafeChunkTextSplitter, // LangChain.js compatible
  SafeChunkNodeParser,   // LlamaIndex.TS compatible
  sendTelegramChunks,    // grammY / Telegraf / node-telegram-bot-api
  sendDiscordChunks,     // discord.js
} from "safechunk/adapters";
```

## Options

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `maxSize` | `number` | `undefined` | Max chunk size in Unicode code points (overrides `target`) |
| `target` | `"telegram" \| "whatsapp" \| "discord" \| "llm"` | `undefined` | Telegram and WhatsApp `4096`, Discord `2000`, LLM `4000` (default) |
| `format` | `"plain" \| "markdown" \| "html"` | `"plain"` | Markup-aware splitting mode |
| `overlap` | `number` | `0` | Code-point overlap between adjacent chunks |

## License

MIT
