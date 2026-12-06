// Example: Using safechunk with LangChain.js for Markdown-safe RAG chunking.
import { SafeChunkTextSplitter } from "safechunk/adapters";

const markdownDoc = `# API Guide

\`\`\`ts
export function fetchItems(limit = 50) {
  return fetch(\`/api/items?limit=\${limit}\`);
}
\`\`\`

Always handle pagination cleanly.
`;

const splitter = new SafeChunkTextSplitter({
  chunkSize: 120,
  chunkOverlap: 20,
  format: "markdown",
});

const docs = splitter.createDocuments([markdownDoc], [{ source: "api-guide.md" }]);
console.log(docs);
