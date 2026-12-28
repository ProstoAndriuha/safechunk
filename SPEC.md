# `safechunk` Specification (`v0.1.0`)

`safechunk` splits long text into chunks while preserving document structure, markup integrity (`markdown` fenced code blocks, `html` tags & entities), and Unicode grapheme boundaries, with identical behavior across Python and TypeScript.

---

## 1. Public API

### Python (`safechunk`, Python >= 3.9)

```python
from typing import Callable, Literal, Optional

Target = Literal["telegram", "whatsapp", "discord", "llm"]
Format = Literal["plain", "markdown", "html"]

TARGET_LIMITS: dict[Target, int] = {
    "telegram": 4096,
    "whatsapp": 4096,
    "discord": 2000,
    "llm": 4000,
}

def chunk(
    text: str,
    *,
    max_size: Optional[int] = None,
    target: Optional[Target] = None,
    format: Format = "plain",
    overlap: int = 0,
    length_fn: Optional[Callable[[str], int]] = None,
) -> list[str]:
    ...
```

### TypeScript (`safechunk`, strict mode, ESM + CJS + `.d.ts`)

```ts
export type Target = "telegram" | "whatsapp" | "discord" | "llm";
export type Format = "plain" | "markdown" | "html";

export interface ChunkOptions {
  maxSize?: number;
  max_size?: number;
  target?: Target;
  format?: Format;
  overlap?: number;
  lengthFn?: (text: string) => number;
}

export const TARGET_LIMITS: Readonly<Record<Target, number>> = {
  telegram: 4096,
  whatsapp: 4096,
  discord: 2000,
  llm: 4000,
};

export function chunk(text: string, options?: ChunkOptions): string[];
```

> **TypeScript option parity:** Both `maxSize` (idiomatic camelCase) and `max_size` (snake_case parity with Python/fixtures) are accepted. If both are provided and differ, `chunk` throws `RangeError`.

---

## 2. Effective `max_size` & Input Validation

### Resolution order
1. Explicit `max_size` / `maxSize` (when not `None` / `undefined`)
2. `TARGET_LIMITS[target]` (when `target` is provided)
3. Default `4000`

### Validation errors
Raise `ValueError` (Python) or `RangeError` (TypeScript) if:
- `max_size` is provided and is not a positive integer (`<= 0`, boolean, float/non-integer, `NaN`, `Infinity`)
- `overlap` is not a non-negative integer (`< 0`, boolean, non-integer, `NaN`, `Infinity`) or `overlap >= effective_max_size`
- `target` is provided (not `None`/`undefined`) and not in `("telegram", "whatsapp", "discord", "llm")`
- `format` is not in `("plain", "markdown", "html")`
- (TypeScript only) both `maxSize` and `max_size` are provided with different values
- The supplied `length_fn` / `lengthFn` is not callable or returns a value other than a non-negative integer.

---

## 3. Length Measurement & Grapheme Integrity

- **Counting:** By default, measure chunk sizes and `overlap` in Unicode code points. An optional synchronous `length_fn` / `lengthFn` sets the unit for both. The callback must be deterministic and may be called on partial strings.
- **Length invariant:** Every normal chunk satisfies `measure(chunk) <= effective_max_size`. Measure the complete serialized output, including reopened and auto-closed tags or fences. Counts need not be additive. If a longer prefix can cost less than a shorter one, the search may produce a smaller chunk than strictly necessary.
- **Empty / whitespace-only input:** Returns `[]`.
- **Single-chunk fast path:** If `measure(text) <= effective_max_size`, returns `[text]` unchanged (after validation).
- **Atomic grapheme clusters:** Never split inside:
  - `\r\n` (CRLF pair)
  - UTF-16 surrogate pairs (handled naturally via Unicode code points)
  - Regional indicator pairs (`U+1F1E6..U+1F1FF`, e.g. `🇺🇦`)
  - Variation selectors (`U+FE00..U+FE0F`, `U+E0100..U+E01EF`), emoji skin-tone modifiers (`U+1F3FB..U+1F3FF`), combining enclosing keycap (`U+20E3`), tag characters (`U+E0020..U+E007F`), and Unicode combining marks (general category `M`: `Mn`, `Mc`, `Me`)
  - ZWJ sequences (`U+200D` joined with the following cluster, e.g. `👨‍👩‍👧‍👦`)
- **Oversized atomic unit:** If a single atomic unit (e.g., one grapheme cluster, HTML tag, HTML comment, or HTML entity) alone exceeds the available budget, emit that single atomic unit rather than splitting it or looping infinitely.

---

## 4. Breakpoint Priority

Within the available budget (accounting for closing overhead of any currently open tags/fences), select the **rightmost** valid breakpoint in the **highest-priority** tier available:

1. **Paragraph break** (`\n\n` or `\r\n\r\n`) — separator is consumed at the split boundary.
2. **Line break** (`\n` or `\r\n`) — separator is consumed at the split boundary. Inside Markdown fenced code blocks or HTML `<pre>`/`<code>`, leading indentation of the next line is preserved.
3. **Sentence boundary** (`. `, `! `, `? ` — sentence punctuation followed by space/tab, outside HTML tags) — punctuation remains at the end of the current chunk; following horizontal whitespace is consumed.
4. **Word boundary** (space `' '` or tab `'\t'`, outside HTML tags) — separating horizontal whitespace is consumed at the split boundary.
5. **Grapheme-safe hard cut** — cut at the rightmost atomic cluster boundary within budget.

---

## 5. Format-Specific Rules

### `plain`
- Pure text splitting using the 5-level breakpoint priority above.

### `markdown`
- **Fenced code block tracking:** Recognizes ` ``` ` or `~~~` fences (`>= 3` identical fence characters at line start with up to 3 leading spaces, plus optional info string). A closing fence must use the same character and have length `>=` the opening fence length.
- **Splitting inside an open fence:**
  - Append `\n<closing_fence>` (or `<closing_fence>` if the chunk body already ends with `\n`) at the end of the current chunk.
  - Prepend `<opening_fence_line>\n` (i.e. the full original opening fence line with info string) at the start of the next chunk.
  - Reserve both closing and reopening overheads in the budget when evaluating breakpoints.
- **No empty fenced blocks:** If an opening fence cannot fit at least 1 body character plus its closing fence inside the chunk, break before the opening fence.
- **Indentation preservation:** When splitting on a line break inside a fenced code block, preserve leading indentation of the next line.
- **Unclosed EOF fences:** Do not synthesize a closing fence at EOF if the original input left a fence unclosed.

### `html`
- **Deterministic scanner:** Recognizes:
  - Opening tags `<tag ...>` (respecting single- and double-quoted attribute values so `>` inside quotes does not terminate the tag)
  - Closing tags `</tag>`
  - Void tags (`br`, `hr`, `img`, `input`, `meta`, `link`, `area`, `base`, `col`, `embed`, `param`, `source`, `track`, `wbr`) and self-closing tags `<.../>`
  - Comments `<!-- ... -->`
  - HTML entities (`&[a-zA-Z0-9]+;`, `&#[0-9]+;`, `&#x[0-9a-fA-F]+;`)
- **Atomicity:** Tags, comments, and entities are atomic units and are never split in half.
- **Open tag stack:** Maintain a LIFO stack of open non-void tags storing `(lowercase_name, raw_open_tag)`. Ignore unmatched/stray closing tags without failing.
- **Splitting with open tags:**
  - Append closing tags `</tag>` in reverse (LIFO) order at the end of chunk `i`.
  - Prepend raw opening tags `<tag ...>` in forward (FIFO) order at the start of chunk `i + 1`.
  - Reserve closing/reopening lengths in the budget.
- **No empty newly-opened tags:** Move the split point before any opening tags that would have zero body content before the split in the current chunk.
- **Indentation preservation:** Preserve leading indentation inside `<pre>` and `<code>`.

---

## 6. `overlap` Rules

- Default is `0`.
- When `overlap > 0`, take up to `overlap` measured units from the end of the previous chunk's content (at an atomic grapheme boundary). A copied separator counts toward the next chunk's total budget.
- If that slice begins mid-word and contains whitespace, advance past the first whitespace run so overlap starts at a word boundary; strip leading spaces/tabs (outside `<pre>`/code).
- In `markdown` and `html`, overlap stops at fence/tag boundaries so unmatched tags or fences are never copied into the next chunk.
- Always clamp overlap as needed to guarantee strict forward progress of at least 1 atomic unit per chunk.

---

## 7. Command-line interface

Both `python -m safechunk` and `npx safechunk` read one UTF-8 document from
standard input, preserving line endings. The options `--format`, `--target`,
`--max-size` and `--overlap` follow the defaults and validation in section 2.
Sizes and overlaps use decimal digits.

By default, join the chunks with `\n---\n` and add no other characters.
`--json` writes a compact JSON array followed by a newline. For empty or
whitespace-only input the respective outputs are an empty string and `[]`
followed by a newline. Invalid options produce a diagnostic on stderr,
no stdout and exit code 2. `--help` exits successfully without reading stdin.
