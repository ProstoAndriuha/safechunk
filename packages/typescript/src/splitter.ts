/** Core text chunking engine for safechunk. */

import { cpLen, segmentGraphemes } from "./grapheme.js";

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

const VALID_TARGETS = new Set<string>(["telegram", "whatsapp", "discord", "llm"]);
const VALID_FORMATS = new Set<string>(["plain", "markdown", "html"]);

const VOID_HTML_TAGS = new Set<string>([
  "area",
  "base",
  "br",
  "col",
  "embed",
  "hr",
  "img",
  "input",
  "link",
  "meta",
  "param",
  "source",
  "track",
  "wbr",
]);

const PRESERVE_INDENT_HTML_TAGS = new Set<string>(["pre", "code"]);

const FENCE_OPEN_RE = /^[ ]{0,3}(`{3,}|~{3,})(.*)$/;
const FENCE_CLOSE_RE = /^[ ]{0,3}(`+|~+)[ \t]*$/;
const HTML_CLOSE_RE = /^<\/([A-Za-z][A-Za-z0-9:-]*)[ \t\r\n]*>/;
const HTML_TAG_START_RE = /^<([A-Za-z][A-Za-z0-9:-]*)(?=[\s/>])/;
const HTML_ENTITY_RE = /^&(?:[A-Za-z][A-Za-z0-9]{1,31}|#[0-9]{1,7}|#x[0-9A-Fa-f]{1,6});/;
const WHITESPACE_RE = /^\s+$/u;

type TokenKind =
  | "CLUSTER"
  | "FENCE_OPEN"
  | "FENCE_CLOSE"
  | "HTML_ATOMIC"
  | "HTML_OPEN"
  | "HTML_CLOSE";

interface Token {
  readonly kind: TokenKind;
  readonly raw: string;
  readonly cpLen: number;
  readonly openPrefix: string;
  readonly closeLine: string;
  readonly tagName: string;
}

interface HtmlEntry {
  readonly tagName: string;
  readonly rawOpen: string;
  readonly inherited: boolean;
  hasContent: boolean;
}

interface FenceState {
  readonly openPrefix: string;
  readonly closeLine: string;
  readonly inherited: boolean;
  hasContent: boolean;
}

class OpenState {
  constructor(
    public fence: FenceState | null,
    public htmlStack: HtmlEntry[],
  ) {}

  clone(): OpenState {
    return new OpenState(
      this.fence ? { ...this.fence } : null,
      this.htmlStack.map((e) => ({ ...e })),
    );
  }

  asInherited(): OpenState {
    return new OpenState(
      this.fence ? { ...this.fence, inherited: true, hasContent: true } : null,
      this.htmlStack.map((e) => ({ ...e, inherited: true, hasContent: true })),
    );
  }

  preserveIndent(): boolean {
    if (this.fence !== null) return true;
    return this.htmlStack.some((e) => PRESERVE_INDENT_HTML_TAGS.has(e.tagName));
  }

  hasEmptyNewWrapper(): boolean {
    if (this.fence !== null && !this.fence.inherited && !this.fence.hasContent) {
      return true;
    }
    return this.htmlStack.some((e) => !e.inherited && !e.hasContent);
  }

  reopenPrefix(): string {
    let out = this.fence ? this.fence.openPrefix : "";
    for (const entry of this.htmlStack) {
      out += entry.rawOpen;
    }
    return out;
  }

  closeSuffix(bodyEndsWithNl: boolean): string {
    let out = "";
    for (let i = this.htmlStack.length - 1; i >= 0; i -= 1) {
      out += `</${this.htmlStack[i].tagName}>`;
    }
    if (this.fence !== null) {
      out += bodyEndsWithNl ? this.fence.closeLine : `\n${this.fence.closeLine}`;
    }
    return out;
  }

  closeLen(bodyEndsWithNl: boolean): number {
    let total = 0;
    for (const entry of this.htmlStack) {
      total += 3 + entry.tagName.length;
    }
    if (this.fence !== null) {
      total += this.fence.closeLine.length;
      if (!bodyEndsWithNl) total += 1;
    }
    return total;
  }
}

interface Candidate {
  readonly tier: number;
  readonly endIdx: number;
  readonly nextStart: number;
  readonly sepTokens: Token[];
  readonly state: OpenState;
  readonly endsWithNl: boolean;
}

function makeToken(
  kind: TokenKind,
  raw: string,
  len: number,
  extra?: Partial<Pick<Token, "openPrefix" | "closeLine" | "tagName">>,
): Token {
  return {
    kind,
    raw,
    cpLen: len,
    openPrefix: extra?.openPrefix ?? "",
    closeLine: extra?.closeLine ?? "",
    tagName: extra?.tagName ?? "",
  };
}

function isNewline(tok: Token): boolean {
  return tok.kind === "CLUSTER" && (tok.raw === "\n" || tok.raw === "\r\n");
}

function isHorizWs(tok: Token): boolean {
  return tok.kind === "CLUSTER" && (tok.raw === " " || tok.raw === "\t");
}

function isAnyWs(tok: Token): boolean {
  return (
    tok.kind === "CLUSTER" &&
    (tok.raw === " " || tok.raw === "\t" || tok.raw === "\n" || tok.raw === "\r\n" || WHITESPACE_RE.test(tok.raw))
  );
}

function isSentencePunct(tok: Token): boolean {
  return tok.kind === "CLUSTER" && (tok.raw === "." || tok.raw === "!" || tok.raw === "?");
}

function clustersToTokens(text: string): Token[] {
  return segmentGraphemes(text).map((c) => makeToken("CLUSTER", c.text, c.cpLen));
}

function splitLinesKeepEnds(text: string): Array<[string, string]> {
  const lines: Array<[string, string]> = [];
  const n = text.length;
  let start = 0;
  let i = 0;
  while (i < n) {
    const ch = text[i];
    if (ch === "\r") {
      if (i + 1 < n && text[i + 1] === "\n") {
        lines.push([text.slice(start, i), "\r\n"]);
        i += 2;
        start = i;
        continue;
      }
      lines.push([text.slice(start, i), "\r"]);
      i += 1;
      start = i;
      continue;
    }
    if (ch === "\n") {
      lines.push([text.slice(start, i), "\n"]);
      i += 1;
      start = i;
      continue;
    }
    i += 1;
  }
  if (start < n) {
    lines.push([text.slice(start, n), ""]);
  }
  return lines;
}

function tokenizeMarkdown(text: string): Token[] {
  const tokens: Token[] = [];
  let activeChar: string | null = null;
  let activeLen = 0;

  for (const [body, ending] of splitLinesKeepEnds(text)) {
    if (activeChar === null) {
      const m = FENCE_OPEN_RE.exec(body);
      if (m !== null) {
        const marker = m[1];
        const info = m[2];
        if (!(marker[0] === "`" && info.includes("`"))) {
          const raw = body + ending;
          const openPrefix = body + (ending !== "" ? ending : "\n");
          tokens.push(
            makeToken("FENCE_OPEN", raw, cpLen(raw), {
              openPrefix,
              closeLine: marker[0].repeat(marker.length),
            }),
          );
          activeChar = marker[0];
          activeLen = marker.length;
          continue;
        }
      }
    } else {
      const m = FENCE_CLOSE_RE.exec(body);
      if (m !== null) {
        const marker = m[1];
        if (marker[0] === activeChar && marker.length >= activeLen) {
          let raw = body + ending;
          if (tokens.length > 0 && isNewline(tokens[tokens.length - 1])) {
            const prevNl = tokens.pop()!;
            raw = prevNl.raw + raw;
          }
          tokens.push(makeToken("FENCE_CLOSE", raw, cpLen(raw)));
          activeChar = null;
          activeLen = 0;
          continue;
        }
      }
    }

    tokens.push(...clustersToTokens(body + ending));
  }

  return tokens;
}

function findTagEnd(text: string, start: number): number {
  const n = text.length;
  let i = start + 1;
  let quote: string | null = null;
  while (i < n) {
    const ch = text[i];
    if (quote !== null) {
      if (ch === quote) {
        quote = null;
      }
    } else {
      if (ch === '"' || ch === "'") {
        quote = ch;
      } else if (ch === ">") {
        return i;
      }
    }
    i += 1;
  }
  return -1;
}

function tokenizeHtml(text: string): Token[] {
  const tokens: Token[] = [];
  const n = text.length;
  let i = 0;
  let plainStart = 0;

  const flushPlain = (end: number): void => {
    if (end > plainStart) {
      tokens.push(...clustersToTokens(text.slice(plainStart, end)));
    }
    plainStart = end;
  };

  while (i < n) {
    const ch = text[i];
    if (ch === "<") {
      if (text.startsWith("<!--", i)) {
        const endIdx = text.indexOf("-->", i + 4);
        if (endIdx !== -1) {
          flushPlain(i);
          const raw = text.slice(i, endIdx + 3);
          tokens.push(makeToken("HTML_ATOMIC", raw, cpLen(raw)));
          i = endIdx + 3;
          plainStart = i;
          continue;
        }
      } else if (i + 1 < n && (text[i + 1] === "!" || text[i + 1] === "?")) {
        const gt = findTagEnd(text, i);
        if (gt !== -1) {
          flushPlain(i);
          const raw = text.slice(i, gt + 1);
          tokens.push(makeToken("HTML_ATOMIC", raw, cpLen(raw)));
          i = gt + 1;
          plainStart = i;
          continue;
        }
      } else {
        const sub = text.slice(i);
        const closeM = HTML_CLOSE_RE.exec(sub);
        if (closeM !== null) {
          flushPlain(i);
          const raw = closeM[0];
          const tagName = closeM[1].toLowerCase();
          tokens.push(makeToken("HTML_CLOSE", raw, cpLen(raw), { tagName }));
          i += raw.length;
          plainStart = i;
          continue;
        }

        const openM = HTML_TAG_START_RE.exec(sub);
        if (openM !== null) {
          const gt = findTagEnd(text, i);
          if (gt !== -1) {
            flushPlain(i);
            const raw = text.slice(i, gt + 1);
            const tagName = openM[1].toLowerCase();
            const isSelfClosing = raw.slice(0, -1).trimEnd().endsWith("/");
            if (isSelfClosing || VOID_HTML_TAGS.has(tagName)) {
              tokens.push(makeToken("HTML_ATOMIC", raw, cpLen(raw)));
            } else {
              tokens.push(makeToken("HTML_OPEN", raw, cpLen(raw), { tagName }));
            }
            i = gt + 1;
            plainStart = i;
            continue;
          }
        }
      }
      i += 1;
      continue;
    }

    if (ch === "&") {
      const entM = HTML_ENTITY_RE.exec(text.slice(i));
      if (entM !== null) {
        flushPlain(i);
        const raw = entM[0];
        tokens.push(makeToken("HTML_ATOMIC", raw, cpLen(raw)));
        i += raw.length;
        plainStart = i;
        continue;
      }
      i += 1;
      continue;
    }

    i += 1;
  }

  flushPlain(n);
  return tokens;
}

function tokenize(text: string, fmt: Format): Token[] {
  if (fmt === "plain") return clustersToTokens(text);
  if (fmt === "markdown") return tokenizeMarkdown(text);
  return tokenizeHtml(text);
}

function advanceState(state: OpenState, tok: Token): void {
  if (tok.kind === "FENCE_OPEN") {
    state.fence = {
      openPrefix: tok.openPrefix,
      closeLine: tok.closeLine,
      inherited: false,
      hasContent: false,
    };
  } else if (tok.kind === "FENCE_CLOSE") {
    state.fence = null;
  } else if (tok.kind === "HTML_OPEN") {
    state.htmlStack.push({
      tagName: tok.tagName,
      rawOpen: tok.raw,
      inherited: false,
      hasContent: false,
    });
  } else if (tok.kind === "HTML_CLOSE") {
    for (let idx = state.htmlStack.length - 1; idx >= 0; idx -= 1) {
      if (state.htmlStack[idx].tagName === tok.tagName) {
        state.htmlStack.splice(idx);
        break;
      }
    }
  } else if (tok.kind === "HTML_ATOMIC" || (tok.kind === "CLUSTER" && !isAnyWs(tok))) {
    if (state.fence !== null) {
      state.fence.hasContent = true;
    }
    for (const entry of state.htmlStack) {
      entry.hasContent = true;
    }
  }
}

// Probe whole prefixes, then refine the window without measuring every grapheme.
function prefixEnd(
  tokens: Token[], start: number, prefix: string, budget: number, measure: (s: string) => number,
): number {
  const fits = (end: number) =>
    measure(prefix + tokens.slice(start, end).map((t) => t.raw).join("")) <= budget;
  let low = start;
  let high = Math.min(tokens.length, start + budget);
  while (fits(high)) {
    if (high === tokens.length) return high;
    low = high;
    high = Math.min(tokens.length, start + 2 * (high - start));
  }
  while (low + 1 < high) {
    const mid = Math.floor((low + high) / 2);
    if (fits(mid)) low = mid;
    else high = mid;
  }
  return low;
}

function computeOverlapTokens(
  tokens: Token[],
  chunkStart: number,
  splitEnd: number,
  nextStart: number,
  sepTokens: Token[],
  overlap: number,
  preserveIndent: boolean,
  maxBodyBudget: number,
  measure?: (s: string) => number,
): Token[] {
  if (overlap <= 0 || nextStart >= tokens.length) {
    return [];
  }

  const firstOrigLen = tokens[nextStart].cpLen;
  if (!measure && firstOrigLen >= maxBodyBudget) {
    return [];
  }

  const collected: Token[] = [];
  let collectedLen = 0;
  let suffix = "";
  let idx = splitEnd - 1;
  while (idx >= chunkStart) {
    const tok = tokens[idx];
    if (tok.kind !== "CLUSTER") break;
    if (measure) {
      suffix = tok.raw + suffix;
      collectedLen = measure(suffix);
    } else {
      collectedLen += tok.cpLen;
    }
    if (collectedLen > overlap) break;
    collected.push(tok);
    idx -= 1;
  }

  if (collected.length === 0) return [];
  collected.reverse();

  const sliceStartIdx = idx + 1;
  if (sliceStartIdx > chunkStart) {
    const prevTok = tokens[sliceStartIdx - 1];
    if (prevTok.kind === "CLUSTER" && !isAnyWs(prevTok) && !isAnyWs(collected[0])) {
      const wsPos = collected.findIndex((t) => isAnyWs(t));
      if (wsPos !== -1) {
        collected.splice(0, wsPos);
      } else {
        return [];
      }
    }
  }

  while (collected.length > 0 && isNewline(collected[0])) {
    collected.shift();
  }
  if (!preserveIndent) {
    while (collected.length > 0 && isHorizWs(collected[0])) {
      collected.shift();
    }
  }

  if (collected.length === 0) return [];

  const sepToUse =
    !preserveIndent && sepTokens.length > 0 && sepTokens.every((t) => isHorizWs(t))
      ? sepTokens.slice(0, 1)
      : sepTokens;
  const combined = [...collected, ...sepToUse];
  if (measure) {
    // Trimming can change tokenization. The next pass checks the full chunk.
    return measure(collected.map((t) => t.raw).join("")) <= overlap ? combined : [];
  }
  let combinedLen = 0;
  for (const t of combined) combinedLen += t.cpLen;

  if (combinedLen + firstOrigLen > maxBodyBudget) {
    return [];
  }

  return combined;
}

function validateOptions(options: ChunkOptions): {
  effectiveMaxSize: number;
  format: Format;
  overlap: number;
} {
  const { maxSize, max_size, target, format = "plain", overlap = 0 } = options;

  if (target !== undefined && !VALID_TARGETS.has(target)) {
    throw new RangeError(`Invalid target: ${String(target)}. Expected "telegram", "whatsapp", "discord", or "llm".`);
  }

  if (!VALID_FORMATS.has(format)) {
    throw new RangeError(`Invalid format: ${String(format)}. Expected "plain", "markdown", or "html".`);
  }

  if (maxSize !== undefined && max_size !== undefined && maxSize !== max_size) {
    throw new RangeError(`Conflicting maxSize (${maxSize}) and max_size (${max_size}) options.`);
  }

  const rawMax = maxSize !== undefined ? maxSize : max_size;
  let effectiveMaxSize: number;
  if (rawMax !== undefined) {
    if (typeof rawMax !== "number" || !Number.isInteger(rawMax) || rawMax <= 0) {
      throw new RangeError(`maxSize must be a positive integer, got ${String(rawMax)}.`);
    }
    effectiveMaxSize = rawMax;
  } else if (target !== undefined) {
    effectiveMaxSize = TARGET_LIMITS[target];
  } else {
    effectiveMaxSize = TARGET_LIMITS.llm;
  }

  if (typeof overlap !== "number" || !Number.isInteger(overlap) || overlap < 0) {
    throw new RangeError(`overlap must be a non-negative integer, got ${String(overlap)}.`);
  }
  if (overlap >= effectiveMaxSize) {
    throw new RangeError(
      `overlap (${overlap}) must be strictly less than effective maxSize (${effectiveMaxSize}).`,
    );
  }

  return { effectiveMaxSize, format, overlap };
}

/** Split text into chunks preserving document structure, markup, and Unicode graphemes. */
export function chunk(text: string, options: ChunkOptions = {}): string[] {
  const { effectiveMaxSize, format, overlap } = validateOptions(options);
  const { lengthFn } = options;
  if (lengthFn !== undefined && typeof lengthFn !== "function") {
    throw new RangeError("lengthFn must be a function.");
  }
  function measure(value: string): number {
    if (!lengthFn) return cpLen(value);
    const size = lengthFn(value);
    if (!Number.isInteger(size) || size < 0) {
      throw new RangeError("lengthFn must return a non-negative integer.");
    }
    return size;
  }

  if (text.length === 0 || text.trim().length === 0) {
    return [];
  }

  if (measure(text) <= effectiveMaxSize) {
    return [text];
  }

  let tokens = tokenize(text, format);
  const chunks: string[] = [];
  let openState = new OpenState(null, []);
  let start = 0;
  let overlapPrefixLen = 0;

  while (start < tokens.length) {
    if (openState.fence === null && openState.htmlStack.length === 0) {
      let allWs = true;
      for (let i = start; i < tokens.length; i += 1) {
        if (!isAnyWs(tokens[i])) {
          allWs = false;
          break;
        }
      }
      if (allWs) break;
    }

    const reopenPrefix = openState.reopenPrefix();
    const reopenLen = cpLen(reopenPrefix);
    let end = tokens.length;
    let fits: boolean;
    if (lengthFn) {
      end = prefixEnd(tokens, start, reopenPrefix, effectiveMaxSize, measure);
      fits = end === tokens.length;
    } else {
      let remainingLen = 0;
      for (let i = start; i < tokens.length; i += 1) {
        remainingLen += tokens[i].cpLen;
      }
      fits = reopenLen + remainingLen <= effectiveMaxSize;
    }
    if (fits) {
      let rem = "";
      for (let i = start; i < tokens.length; i += 1) {
        rem += tokens[i].raw;
      }
      chunks.push(reopenPrefix + rem);
      break;
    }

    const simState = openState.asInherited();
    let usedLen = reopenLen;
    const candidates = new Map<number, Candidate[]>();
    function record(candidate: Candidate): void {
      const previous = candidates.get(candidate.tier);
      if (lengthFn && previous) previous.push(candidate);
      else candidates.set(candidate.tier, [candidate]);
    }
    let hasNonWs = false;
    const minNextStart = start + overlapPrefixLen;

    let k = start;
    const nTokens = tokens.length;
    while (k < end) {
      const tok = tokens[k];
      if (!lengthFn && usedLen + tok.cpLen > effectiveMaxSize) {
        break;
      }

      advanceState(simState, tok);
      usedLen += tok.cpLen;
      if (tok.kind !== "CLUSTER" || !isAnyWs(tok)) {
        hasNonWs = true;
      }
      k += 1;

      if (k === nTokens) {
        record({
          tier: 1,
          endIdx: k,
          nextStart: k,
          sepTokens: [],
          state: simState.clone(),
          endsWithNl: isNewline(tokens[k - 1]),
        });
        break;
      }

      const endsWithNl = isNewline(tokens[k - 1]);
      if (!lengthFn && usedLen + simState.closeLen(endsWithNl) > effectiveMaxSize) {
        continue;
      }

      if (simState.hasEmptyNewWrapper()) {
        continue;
      }

      const preserveIndent = simState.preserveIndent();
      if (!preserveIndent && !hasNonWs) {
        continue;
      }

      const nxt = tokens[k];

      // Tier 1: Paragraph break
      if (isNewline(nxt) && k + 1 < nTokens && isNewline(tokens[k + 1])) {
        if (k + 2 > minNextStart) {
          record({
            tier: 1,
            endIdx: k,
            nextStart: k + 2,
            sepTokens: tokens.slice(k, k + 2),
            state: simState.clone(),
            endsWithNl,
          });
        }
        continue;
      }

      // Tier 2: Line break
      if (isNewline(nxt)) {
        if (k + 1 > minNextStart) {
          record({
            tier: 2,
            endIdx: k,
            nextStart: k + 1,
            sepTokens: tokens.slice(k, k + 1),
            state: simState.clone(),
            endsWithNl,
          });
        }
        continue;
      }

      // Tier 3: Sentence boundary
      if (isSentencePunct(tokens[k - 1]) && isHorizWs(nxt)) {
        let ns = k;
        while (ns < nTokens && isHorizWs(tokens[ns])) {
          ns += 1;
        }
        if (ns > minNextStart) {
          record({
            tier: 3,
            endIdx: k,
            nextStart: ns,
            sepTokens: tokens.slice(k, ns),
            state: simState.clone(),
            endsWithNl,
          });
        }
        continue;
      }

      // Tier 4: Word boundary
      if (isHorizWs(nxt) && (hasNonWs || !preserveIndent)) {
        if (!isHorizWs(tokens[k - 1])) {
          let ns = k;
          while (ns < nTokens && isHorizWs(tokens[ns])) {
            ns += 1;
          }
          if (ns > minNextStart) {
            record({
              tier: 4,
              endIdx: k,
              nextStart: ns,
              sepTokens: tokens.slice(k, ns),
              state: simState.clone(),
              endsWithNl,
            });
          }
          continue;
        }
      }

      // Tier 5: Grapheme-safe hard cut
      if (k > minNextStart) {
        record({
          tier: 5,
          endIdx: k,
          nextStart: k,
          sepTokens: [],
          state: simState.clone(),
          endsWithNl,
        });
      }
    }

    let chosen: Candidate | undefined;
    for (const tier of [1, 2, 3, 4, 5]) {
      const choices = candidates.get(tier);
      if (!choices) continue;
      for (let i = choices.length - 1; i >= 0; i -= 1) {
        const candidate = choices[i];
        if (lengthFn) {
          // Tokenizers can merge across boundaries. Check the exact output.
          const body = tokens.slice(start, candidate.endIdx).map((t) => t.raw).join("");
          const suffix = candidate.state.closeSuffix(candidate.endsWithNl);
          if (measure(reopenPrefix + body + suffix) > effectiveMaxSize) continue;
        }
        chosen = candidate;
        break;
      }
      if (chosen) break;
    }

    if (!chosen && lengthFn && overlapPrefixLen) {
      // Retry without optional overlap before emitting an oversized atom.
      start += overlapPrefixLen;
      overlapPrefixLen = 0;
      continue;
    }
    if (chosen === undefined) {
      const fallbackState = openState.asInherited();
      let endIdx = Math.min(nTokens, Math.max(start + 1, minNextStart + 1));
      for (let idx = start; idx < endIdx; idx += 1) {
        advanceState(fallbackState, tokens[idx]);
      }
      while (endIdx < nTokens && fallbackState.hasEmptyNewWrapper()) {
        advanceState(fallbackState, tokens[endIdx]);
        endIdx += 1;
      }
      chosen = {
        tier: 5,
        endIdx,
        nextStart: endIdx,
        sepTokens: [],
        state: fallbackState,
        endsWithNl: isNewline(tokens[endIdx - 1]),
      };
    }

    let body = "";
    for (let idx = start; idx < chosen.endIdx; idx += 1) {
      body += tokens[idx].raw;
    }
    const closeSuffix = chosen.state.closeSuffix(chosen.endsWithNl);
    chunks.push(reopenPrefix + body + closeSuffix);

    const nextOpen = chosen.state.asInherited();
    const nextStart = chosen.nextStart;
    let nextOverlapPrefixLen = 0;

    if (overlap > 0 && nextStart < nTokens) {
      const nextReopenLen = cpLen(nextOpen.reopenPrefix());
      const nextCloseLen = nextOpen.closeLen(false);
      const maxBodyBudget = effectiveMaxSize - nextReopenLen - nextCloseLen;
      const overlapTokens = computeOverlapTokens(
        tokens,
        start,
        chosen.endIdx,
        nextStart,
        chosen.sepTokens,
        overlap,
        nextOpen.preserveIndent(),
        maxBodyBudget,
        lengthFn ? measure : undefined,
      );
      if (overlapTokens.length > 0) {
        nextOverlapPrefixLen = overlapTokens.length;
        tokens = [
          ...tokens.slice(0, nextStart),
          ...overlapTokens,
          ...tokens.slice(nextStart),
        ];
      }
    }

    openState = nextOpen;
    start = nextStart;
    overlapPrefixLen = nextOverlapPrefixLen;
  }

  return chunks;
}
