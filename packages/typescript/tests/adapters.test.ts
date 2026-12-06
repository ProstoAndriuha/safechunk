import { describe, expect, it } from "vitest";
import {
  SafeChunkNodeParser,
  SafeChunkTextSplitter,
  chunkDiscord,
  chunkTelegram,
  sendDiscordChunks,
  sendTelegramChunks,
} from "../src/adapters.js";

describe("safechunk adapters", () => {
  it("SafeChunkTextSplitter creates and splits LangChain-compatible documents", () => {
    const splitter = new SafeChunkTextSplitter({ chunkSize: 20, format: "html" });
    const docs = splitter.createDocuments(
      ["<b>Hello world from chunks</b>"],
      [{ source: "guide.html" }],
    );

    expect(docs).toEqual([
      {
        pageContent: "<b>Hello world</b>",
        metadata: { source: "guide.html", chunk_index: 0, chunk_total: 2 },
      },
      {
        pageContent: "<b>from chunks</b>",
        metadata: { source: "guide.html", chunk_index: 1, chunk_total: 2 },
      },
    ]);

    const split = new SafeChunkTextSplitter({ chunkSize: 12, format: "plain" }).splitDocuments([
      { pageContent: "alpha beta gamma delta", metadata: { id: 1 } },
    ]);
    expect(split.map((d) => d.pageContent)).toEqual(["alpha beta", "gamma delta"]);
    expect(split[0].metadata).toEqual({ id: 1, chunk_index: 0, chunk_total: 2 });
  });

  it("SafeChunkTextSplitter throws RangeError on mismatched metadatas length", () => {
    const splitter = new SafeChunkTextSplitter({ chunkSize: 20 });
    expect(() => splitter.createDocuments(["a", "b"], [{ id: 1 }])).toThrow(RangeError);
  });

  it("SafeChunkNodeParser creates LlamaIndex-compatible nodes", () => {
    const parser = new SafeChunkNodeParser({ chunkSize: 25, format: "markdown" });
    const nodes = parser.getNodesFromDocuments([
      { text: "```py\n    x = 1\n    y = 2\n```", metadata: { file: "app.py" } },
    ]);

    expect(nodes).toEqual([
      {
        text: "```py\n    x = 1\n```",
        metadata: { file: "app.py", chunk_index: 0, chunk_total: 2 },
      },
      {
        text: "```py\n    y = 2\n```",
        metadata: { file: "app.py", chunk_index: 1, chunk_total: 2 },
      },
    ]);
  });

  it("chunkTelegram and sendTelegramChunks preserve HTML tags", async () => {
    const html = "<b>Hello world from chunks</b>";
    expect(chunkTelegram(html, { maxSize: 20 })).toEqual([
      "<b>Hello world</b>",
      "<b>from chunks</b>",
    ]);

    const sent: string[] = [];
    const res = await sendTelegramChunks(
      async (part) => {
        sent.push(part);
        return part.length;
      },
      html,
      { maxSize: 20 },
    );
    expect(res).toEqual([18, 18]);
    expect(sent).toEqual(["<b>Hello world</b>", "<b>from chunks</b>"]);
  });

  it("chunkDiscord and sendDiscordChunks preserve fenced code blocks", async () => {
    const code = "```py\n    x = 1\n    y = 2\n```";
    expect(chunkDiscord(code, { maxSize: 25 })).toEqual([
      "```py\n    x = 1\n```",
      "```py\n    y = 2\n```",
    ]);

    const sent: string[] = [];
    const res = await sendDiscordChunks(
      async (part) => {
        sent.push(part);
        return part;
      },
      code,
      { maxSize: 25 },
    );
    expect(res).toEqual(sent);
    expect(sent).toEqual(["```py\n    x = 1\n```", "```py\n    y = 2\n```"]);
  });
});
