/** Zero-dependency adapters for LangChain.js, LlamaIndex.TS, Telegram, and Discord. */

import { TARGET_LIMITS, chunk, type Format, type Target } from "./splitter.js";

export interface DocumentLike {
  pageContent: string;
  metadata: Record<string, unknown>;
}

export interface NodeLike {
  text: string;
  metadata: Record<string, unknown>;
}

export interface SplitterAdapterOptions {
  chunkSize?: number;
  chunkOverlap?: number;
  target?: Target;
  format?: Format;
  addChunkMetadata?: boolean;
}

/**
 * LangChain.js-compatible text splitter backed by `safechunk`.
 * Structurally compatible with `@langchain/core/documents` (`Document`).
 */
export class SafeChunkTextSplitter {
  readonly chunkSize?: number;
  readonly chunkOverlap: number;
  readonly target?: Target;
  readonly format: Format;
  readonly addChunkMetadata: boolean;

  constructor(options: SplitterAdapterOptions = {}) {
    this.chunkSize = options.chunkSize;
    this.chunkOverlap = options.chunkOverlap ?? 0;
    this.target = options.target;
    this.format = options.format ?? "markdown";
    this.addChunkMetadata = options.addChunkMetadata ?? true;
  }

  splitText(text: string): string[] {
    return chunk(text, {
      maxSize: this.chunkSize,
      target: this.target,
      format: this.format,
      overlap: this.chunkOverlap,
    });
  }

  createDocuments(
    texts: readonly string[],
    metadatas?: readonly Record<string, unknown>[],
  ): DocumentLike[] {
    if (metadatas !== undefined && metadatas.length !== texts.length) {
      throw new RangeError("metadatas must have the same length as texts");
    }

    const docs: DocumentLike[] = [];
    for (let i = 0; i < texts.length; i += 1) {
      const baseMeta = metadatas?.[i] ?? {};
      const parts = this.splitText(texts[i]);
      const total = parts.length;
      for (let idx = 0; idx < total; idx += 1) {
        const metadata: Record<string, unknown> = this.addChunkMetadata
          ? { ...baseMeta, chunk_index: idx, chunk_total: total }
          : { ...baseMeta };
        docs.push({ pageContent: parts[idx], metadata });
      }
    }
    return docs;
  }

  splitDocuments(documents: Iterable<DocumentLike>): DocumentLike[] {
    const out: DocumentLike[] = [];
    for (const doc of documents) {
      const baseMeta = doc.metadata ?? {};
      const parts = this.splitText(doc.pageContent);
      const total = parts.length;
      for (let idx = 0; idx < total; idx += 1) {
        const metadata: Record<string, unknown> = this.addChunkMetadata
          ? { ...baseMeta, chunk_index: idx, chunk_total: total }
          : { ...baseMeta };
        out.push({ pageContent: parts[idx], metadata });
      }
    }
    return out;
  }
}

/**
 * LlamaIndex.TS-compatible node parser backed by `safechunk`.
 */
export class SafeChunkNodeParser {
  readonly chunkSize?: number;
  readonly chunkOverlap: number;
  readonly target?: Target;
  readonly format: Format;
  readonly addChunkMetadata: boolean;

  constructor(options: SplitterAdapterOptions = {}) {
    this.chunkSize = options.chunkSize;
    this.chunkOverlap = options.chunkOverlap ?? 0;
    this.target = options.target;
    this.format = options.format ?? "markdown";
    this.addChunkMetadata = options.addChunkMetadata ?? true;
  }

  splitText(text: string): string[] {
    return chunk(text, {
      maxSize: this.chunkSize,
      target: this.target,
      format: this.format,
      overlap: this.chunkOverlap,
    });
  }

  getNodesFromDocuments(
    documents: Iterable<{ text?: string; getText?: () => string; metadata?: Record<string, unknown> }>,
  ): NodeLike[] {
    const nodes: NodeLike[] = [];
    for (const doc of documents) {
      const rawText = typeof doc.getText === "function" ? doc.getText() : doc.text ?? "";
      const baseMeta = doc.metadata ?? {};
      const parts = this.splitText(rawText);
      const total = parts.length;
      for (let idx = 0; idx < total; idx += 1) {
        const metadata: Record<string, unknown> = this.addChunkMetadata
          ? { ...baseMeta, chunk_index: idx, chunk_total: total }
          : { ...baseMeta };
        nodes.push({ text: parts[idx], metadata });
      }
    }
    return nodes;
  }
}

export interface BotChunkOptions {
  format?: Format;
  maxSize?: number;
  overlap?: number;
}

/** Split text safely for Telegram's 4096-character limit (HTML or Markdown). */
export function chunkTelegram(text: string, options: BotChunkOptions = {}): string[] {
  return chunk(text, {
    maxSize: options.maxSize ?? TARGET_LIMITS.telegram,
    target: "telegram",
    format: options.format ?? "html",
    overlap: options.overlap ?? 0,
  });
}

/** Send chunked Telegram messages via grammY (`ctx.reply`), Telegraf, or node-telegram-bot-api. */
export async function sendTelegramChunks<T>(
  sendFn: (part: string) => Promise<T> | T,
  text: string,
  options: BotChunkOptions = {},
): Promise<T[]> {
  const results: T[] = [];
  for (const part of chunkTelegram(text, options)) {
    results.push(await sendFn(part));
  }
  return results;
}

/** Split text safely for Discord's 2000-character limit preserving fenced code blocks. */
export function chunkDiscord(text: string, options: BotChunkOptions = {}): string[] {
  return chunk(text, {
    maxSize: options.maxSize ?? TARGET_LIMITS.discord,
    target: "discord",
    format: options.format ?? "markdown",
    overlap: options.overlap ?? 0,
  });
}

/** Send chunked Discord messages via discord.js (`channel.send`, `message.reply`, `interaction.followUp`). */
export async function sendDiscordChunks<T>(
  sendFn: (part: string) => Promise<T> | T,
  text: string,
  options: BotChunkOptions = {},
): Promise<T[]> {
  const results: T[] = [];
  for (const part of chunkDiscord(text, options)) {
    results.push(await sendFn(part));
  }
  return results;
}
