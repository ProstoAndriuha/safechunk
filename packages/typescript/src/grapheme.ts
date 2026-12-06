/** Unicode grapheme cluster segmentation with zero runtime dependencies. */

export interface Cluster {
  readonly text: string;
  readonly cpLen: number;
}

const COMBINING_MARK_RE = /^\p{M}$/u;

/** Return length in Unicode code points (matches Python's len(str)). */
export function cpLen(text: string): number {
  let count = 0;
  for (let i = 0; i < text.length; ) {
    const cp = text.codePointAt(i)!;
    i += cp > 0xffff ? 2 : 1;
    count += 1;
  }
  return count;
}

function isRegionalIndicator(cp: number): boolean {
  return cp >= 0x1f1e6 && cp <= 0x1f1ff;
}

function isExtend(ch: string, cp: number): boolean {
  if (cp === 0x20e3) return true;
  if ((cp >= 0xfe00 && cp <= 0xfe0f) || (cp >= 0xe0100 && cp <= 0xe01ef)) {
    return true;
  }
  if (cp >= 0x1f3fb && cp <= 0x1f3ff) return true;
  if (cp >= 0xe0020 && cp <= 0xe007f) return true;
  return COMBINING_MARK_RE.test(ch);
}

/** Split text into atomic grapheme clusters safe for chunking. */
export function segmentGraphemes(text: string): Cluster[] {
  const cps = Array.from(text);
  const clusters: Cluster[] = [];
  const n = cps.length;
  let i = 0;

  while (i < n) {
    const ch = cps[i];
    const cp = ch.codePointAt(0)!;

    if (ch === "\r" && i + 1 < n && cps[i + 1] === "\n") {
      clusters.push({ text: "\r\n", cpLen: 2 });
      i += 2;
      continue;
    }

    const start = i;
    i += 1;

    if (isRegionalIndicator(cp)) {
      if (i < n && isRegionalIndicator(cps[i].codePointAt(0)!)) {
        i += 1;
      }
      while (i < n && isExtend(cps[i], cps[i].codePointAt(0)!)) {
        i += 1;
      }
      const seg = cps.slice(start, i).join("");
      clusters.push({ text: seg, cpLen: i - start });
      continue;
    }

    while (i < n) {
      const nxt = cps[i];
      const nxtCp = nxt.codePointAt(0)!;
      if (isExtend(nxt, nxtCp)) {
        i += 1;
        continue;
      }
      if (nxtCp === 0x200d && i + 1 < n) {
        i += 1;
        if (i < n) {
          const baseCp = cps[i].codePointAt(0)!;
          i += 1;
          if (isRegionalIndicator(baseCp) && i < n && isRegionalIndicator(cps[i].codePointAt(0)!)) {
            i += 1;
          }
        }
        continue;
      }
      break;
    }

    const seg = cps.slice(start, i).join("");
    clusters.push({ text: seg, cpLen: i - start });
  }

  return clusters;
}
