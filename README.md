# safechunk

Intelligent, zero-dependency text chunking for **Telegram**, **Discord**, and **LLMs** with identical behavior in **Python** and **TypeScript**.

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

## Features

- **Zero runtime dependencies** — standard library only in both Python and TypeScript.
- **100% cross-language parity** — both packages pass the same shared JSON fixture suite in [`fixtures/`](./fixtures).
- **Markup-safe splitting** — auto-closes and reopens Markdown fenced code blocks (` ``` `, `~~~`) and nested HTML tags (`<b>`, `<i>`, `<code>`, `<pre>`, `<a href="...">`, etc.) without breaking entities or attributes.
- **Unicode-safe** — counts length in Unicode code points and never splits CRLF pairs, surrogate pairs, ZWJ emoji (`👨‍👩‍👧‍👦`), flags (`🇺🇦`), skin tones, or combining marks.
- **Built-in presets** — `telegram` (`4096`), `discord` (`2000`), and `llm` (`4000`, default).

## Options

| Option (Python / TS) | Type | Default | Description |
| --- | --- | --- | --- |
| `max_size` / `maxSize` | `int` / `number` | `None` / `undefined` | Max chunk length in Unicode code points (overrides `target`) |
| `target` | `"telegram" \| "discord" \| "llm"` | `None` / `undefined` | Platform limit (`4096`, `2000`, `4000`) |
| `format` | `"plain" \| "markdown" \| "html"` | `"plain"` | Markup-aware splitting mode |
| `overlap` | `int` / `number` | `0` | Code-point overlap copied into the next chunk |

## Breakpoint Priority

1. Paragraph break (`\n\n` / `\r\n\r\n`)
2. Line break (`\n` / `\r\n`, preserving code indentation inside fences and `<pre>`/`<code>`)
3. Sentence boundary (`. `, `! `, `? `)
4. Word boundary (space / tab)
5. Grapheme-safe hard cut

## Packages & Links

- **PyPI:** https://pypi.org/project/safechunk/
- **npm:** https://www.npmjs.com/package/safechunk
- **Specification:** [`SPEC.md`](./SPEC.md)
- **Shared Fixtures:** [`fixtures/`](./fixtures)

## License

MIT
