"""Split a UTF-8 document from standard input."""

import argparse
import json
import sys

from . import TARGET_LIMITS, chunk


def _decimal(value: str) -> int:
    if not value.isascii() or not value.isdecimal():
        raise argparse.ArgumentTypeError("expected decimal digits")
    return int(value)


def main() -> None:
    parser = argparse.ArgumentParser(prog="safechunk", description=__doc__, allow_abbrev=False)
    parser.add_argument("--format", choices=("plain", "markdown", "html"), default="plain")
    parser.add_argument("--target", choices=TARGET_LIMITS)
    parser.add_argument("--max-size", type=_decimal, metavar="N")
    parser.add_argument("--overlap", type=_decimal, default=0, metavar="N")
    parser.add_argument("--json", action="store_true", help="write a JSON array instead of separated chunks")
    args = parser.parse_args()

    try:
        parts = chunk(
            sys.stdin.buffer.read().decode("utf-8"),
            format=args.format,
            target=args.target,
            max_size=args.max_size,
            overlap=args.overlap,
        )
    except ValueError as error:
        parser.error(str(error))

    if args.json:
        output = json.dumps(parts, ensure_ascii=False, separators=(",", ":")) + "\n"
    else:
        output = "\n---\n".join(parts)
    sys.stdout.buffer.write(output.encode("utf-8"))


if __name__ == "__main__":
    main()
