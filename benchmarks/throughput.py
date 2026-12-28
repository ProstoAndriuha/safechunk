"""Run both implementations on identical 1 MB UTF-8 documents from this checkout."""

import json
import platform
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

HERE = Path(__file__).resolve().parent
PACKAGES = HERE.parent / "packages"
sys.path.insert(0, str(PACKAGES / "python" / "src"))
from safechunk import chunk  # noqa: E402

BYTES = 1_000_000
LIMIT = 4000
RUNS = 3
PARAGRAPH = (
    "In the morning, the river reflects the trees on both banks. "
    "午后，云影掠过河面，风把小船慢慢推向岸边。🛶 "
    "Follow the path upstream and turn at the old bridge. "
)
BLOCKS = {
    "markdown": f"## Field notes\n\n{PARAGRAPH * 4}\n\n```py\nprint('river')\n```\n\n",
    "html": (
        f"<section><h2>Field notes</h2><p>{PARAGRAPH * 4}"
        "<b>River &amp; <i>bank</i></b></p></section>\n"
    ),
}


def benchmark(fmt, block):
    # Pad with ASCII to keep whole blocks, including all tags and fences.
    copies, padding = divmod(BYTES, len(block.encode("utf-8")))
    text = block * copies + "x" * padding
    payload = text.encode("utf-8")
    print(f"{fmt} ({len(payload)} bytes)", flush=True)

    command = ["node", str(HERE / "throughput.mjs"), fmt, str(LIMIT), str(RUNS)]
    node = json.loads(subprocess.check_output(command, input=payload))
    chunk(text, format=fmt, max_size=LIMIT)  # warm up
    samples = []
    for _ in range(RUNS):
        start = perf_counter()
        parts = chunk(text, format=fmt, max_size=LIMIT)
        samples.append(perf_counter() - start)

    if parts != node["parts"]:
        sys.exit(f"{fmt}: Python and TypeScript produced different chunks")
    print(f"  {len(parts)} identical chunks")
    for runtime, times in [
        (f"Python {platform.python_version()}", samples),
        (f"Node {node['version']}", node["samples"]),
    ]:
        seconds = median(times)
        print(f"  {runtime}: {seconds:.4f} s, {len(payload) / 1e6 / seconds:.3f} MB/s")


if __name__ == "__main__":
    if not (PACKAGES / "typescript" / "dist" / "index.js").is_file():
        sys.exit("Run npm ci && npm run build in packages/typescript first.")
    for name, source in BLOCKS.items():
        benchmark(name, source)
