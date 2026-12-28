#!/usr/bin/env node
import { readFileSync } from "node:fs";
import { chunk, type ChunkOptions, type Format, type Target } from "./index.js";

const help = [
  "Split a UTF-8 document from standard input.",
  "",
  "Usage: safechunk [--format plain|markdown|html] [--target telegram|discord|llm]",
  "                 [--max-size N] [--overlap N] [--json]",
  "",
  "--json  Write a JSON array instead of separated chunks.",
].join("\n");

function main(args: string[]): void {
  const options: ChunkOptions = {};
  let json = false;

  // Keep the CLI usable on Node 18.0, which predates util.parseArgs.
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === "--help" || arg === "-h") {
      console.log(help);
      return;
    }
    if (arg === "--json") {
      json = true;
      continue;
    }
    const match = /^--(format|target|max-size|overlap)(?:=(.*))?$/.exec(arg);
    if (!match) throw new Error("Unknown option: " + arg);
    const [, name, inline] = match;
    const value = inline ?? args[++i];
    if (value === undefined || value.startsWith("-")) {
      throw new Error("Expected a value for --" + name);
    }
    if (name === "format") {
      options.format = value as Format;
    } else if (name === "target") {
      options.target = value as Target;
    } else {
      if (!/^[0-9]+$/.test(value)) throw new Error("Expected decimal digits for --" + name);
      options[name === "max-size" ? "maxSize" : "overlap"] = Number(value);
    }
  }

  const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  const parts = chunk(decoder.decode(readFileSync(0)), options);
  process.stdout.write(json ? JSON.stringify(parts) + "\n" : parts.join("\n---\n"));
}

try {
  main(process.argv.slice(2));
} catch (error) {
  console.error("safechunk:", error instanceof Error ? error.message : error);
  process.exitCode = 2;
}
