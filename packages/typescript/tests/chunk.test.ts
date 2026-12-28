import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { TARGET_LIMITS, chunk, type ChunkOptions, type Format, type Target } from "../src/index.js";

interface FixtureCase {
  id: string;
  measure?: "utf8" | "pairs";
  input: {
    text: string;
    max_size?: number;
    target?: Target;
    format?: Format;
    overlap?: number;
  };
  expected?: string[];
  expected_error?: boolean;
}

interface FixtureFile {
  version: string;
  cases: FixtureCase[];
}

const here = dirname(fileURLToPath(import.meta.url));
const fixturesDir = resolve(here, "../../../fixtures");

function loadCases(filename: string): FixtureCase[] {
  const raw = readFileSync(resolve(fixturesDir, filename), "utf-8");
  return (JSON.parse(raw) as FixtureFile).cases;
}

const allCases = [...loadCases("basic.json"), ...loadCases("edge_cases.json")];
const validCases = allCases.filter((c) => !c.expected_error);
const errorCases = allCases.filter((c) => c.expected_error);

describe("safechunk shared fixtures", () => {
  it.each(validCases)("$id", (testCase) => {
    const { text, ...rest } = testCase.input;
    const result = chunk(text, rest as ChunkOptions);
    expect(result).toEqual(testCase.expected);
  });

  it.each(errorCases)("$id throws RangeError", (testCase) => {
    const { text, ...rest } = testCase.input;
    expect(() => chunk(text, rest as ChunkOptions)).toThrow(RangeError);
  });
});

describe("safechunk TypeScript specifics", () => {
  it.each(loadCases("custom_length.json"))("$id", ({ input, measure, expected }) => {
    const { text, ...options } = input;
    const measures = {
      utf8: (s: string) => new TextEncoder().encode(s).length,
      pairs: (s: string) => Math.ceil(Array.from(s).length / 2),
    };
    expect(chunk(text, { ...options, lengthFn: measures[measure!] })).toEqual(expected);
  });

  it("validates the callback and its result", () => {
    expect(() => chunk("abc", { lengthFn: 3 as never })).toThrow(RangeError);
    for (const value of [true, -1, 0.5, Infinity, NaN, "1"]) {
      expect(() => chunk("abc", { lengthFn: () => value as number })).toThrow(RangeError);
    }
    expect(chunk("abc", { maxSize: 1, lengthFn: () => 0 })).toEqual(["abc"]);
  });

  it("supports camelCase maxSize and rejects conflicting maxSize/max_size", () => {
    expect(chunk("aaaa bbbb cccc", { maxSize: 9 })).toEqual(["aaaa bbbb", "cccc"]);
    expect(() => chunk("hello", { maxSize: 10, max_size: 12 })).toThrow(RangeError);
  });

  it("applies TARGET_LIMITS defaults", () => {
    expect(TARGET_LIMITS).toEqual({ telegram: 4096, whatsapp: 4096, discord: 2000, llm: 4000 });
    expect(chunk("a".repeat(2005), { target: "discord" }).map((s) => s.length)).toEqual([2000, 5]);
    expect(chunk("b".repeat(4100), { target: "telegram" }).map((s) => s.length)).toEqual([4096, 4]);
    expect(chunk("c".repeat(4005)).map((s) => s.length)).toEqual([4000, 5]);
  });

  it("keeps graphemes and CRLF intact at the WhatsApp limit", () => {
    const prefix = "a".repeat(4095);
    expect(chunk(prefix + "🚀", { target: "whatsapp" })).toEqual([prefix + "🚀"]);
    expect(chunk(prefix + "👩🏽‍💻", { target: "whatsapp" })).toEqual([prefix, "👩🏽‍💻"]);
    expect(chunk(prefix + "\r\nend", { target: "whatsapp" })).toEqual([prefix, "end"]);
  });

  it("emits oversized single grapheme cluster without splitting", () => {
    expect(chunk("👨‍👩‍👧‍👦", { maxSize: 2 })).toEqual(["👨‍👩‍👧‍👦"]);
  });

  it("preserves indentation inside HTML <pre><code>", () => {
    const html = "<pre><code>    a = 1\n    b = 2\n    c = 3</code></pre>";
    expect(chunk(html, { maxSize: 33, format: "html" })).toEqual([
      "<pre><code>    a = 1</code></pre>",
      "<pre><code>    b = 2</code></pre>",
      "<pre><code>    c = 3</code></pre>",
    ]);
  });

  it("does not synthesize closing fence at EOF for unclosed markdown fence", () => {
    const md = "```py\nline1\nline2\nline3";
    expect(chunk(md, { maxSize: 18, format: "markdown" })).toEqual([
      "```py\nline1\n```",
      "```py\nline2\nline3",
    ]);
  });

  it("clamps overlap to guarantee forward progress", () => {
    const res = chunk("abcdefghij klmnop", { maxSize: 6, overlap: 5 });
    expect(res.length).toBeGreaterThanOrEqual(2);
    for (const part of res) {
      expect(Array.from(part).length).toBeLessThanOrEqual(6);
    }
  });
});
