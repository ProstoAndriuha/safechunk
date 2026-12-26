import { readFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import { chunk } from "../packages/typescript/dist/index.js";

const [format, limit, runs] = process.argv.slice(2);
const options = { format, maxSize: Number(limit) };
const text = readFileSync(0, "utf8");

chunk(text, options); // warm up
const samples = [];
let parts;
for (let i = 0; i < Number(runs); i++) {
  const start = performance.now();
  parts = chunk(text, options);
  samples.push((performance.now() - start) / 1000);
}

process.stdout.write(JSON.stringify({ version: process.version, samples, parts }));
