import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { build } from "tsup";
import { afterAll, beforeAll, expect, it } from "vitest";

interface CliCase {
  id: string;
  args: string[];
  stdin: string;
  stdout?: string;
  error?: boolean;
}

const fixture = new URL("../../../fixtures/cli.json", import.meta.url);
const cases: CliCase[] = JSON.parse(readFileSync(fixture, "utf8")).cases;
const manifest = readFileSync(new URL("../package.json", import.meta.url), "utf8");
const pkg = JSON.parse(manifest);
const root = mkdtempSync(join(tmpdir(), "safechunk-cli-"));

beforeAll(async () => {
  writeFileSync(join(root, "package.json"), manifest);
  await build({ outDir: join(root, "dist"), format: ["esm"], dts: false, silent: true });
});

afterAll(() => rmSync(root, { recursive: true, force: true }));

it.each(cases)("$id", ({ args, stdin, stdout, error }) => {
  expect(pkg.bin?.safechunk).toBeDefined();
  const result = spawnSync(process.execPath, [join(root, pkg.bin.safechunk), ...args], {
    input: stdin,
    encoding: "utf8",
  });
  expect(result.status, result.stderr).toBe(error ? 2 : 0);
  expect(result.stdout).toBe(stdout ?? "");
  expect(Boolean(result.stderr)).toBe(Boolean(error));
});
