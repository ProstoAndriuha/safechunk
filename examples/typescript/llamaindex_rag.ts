// Example: Using safechunk with LlamaIndex.TS for code-block-safe node parsing.
import { SafeChunkNodeParser } from "safechunk/adapters";

const parser = new SafeChunkNodeParser({
  chunkSize: 120,
  chunkOverlap: 20,
  format: "markdown",
});

const nodes = parser.getNodesFromDocuments([
  {
    text: "```ts\nexport const add = (a: number, b: number) => a + b;\nexport const mul = (a: number, b: number) => a * b;\n```",
    metadata: { file: "math.ts" },
  },
]);

console.log(nodes);
