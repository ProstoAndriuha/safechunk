# safechunk

Intelligent text chunking for Telegram, Discord, and LLMs with Markdown, HTML, and Unicode grapheme safety. Zero runtime dependencies.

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

## Options

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `maxSize` | `number` | `undefined` | Max chunk size in Unicode code points (overrides `target`) |
| `target` | `"telegram" \| "discord" \| "llm"` | `undefined` | Preset limit (`4096`, `2000`, `4000`; default `4000`) |
| `format` | `"plain" \| "markdown" \| "html"` | `"plain"` | Markup-aware splitting mode |
| `overlap` | `number` | `0` | Code-point overlap between adjacent chunks |

## License

MIT
