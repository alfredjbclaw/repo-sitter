#!/usr/bin/env python3
"""durfmt: seconds -> human duration."""
import sys

UNITS = [("d", "day", 86400), ("h", "hour", 3600), ("m", "minute", 60), ("s", "second", 1)]


def fmt(seconds, long=False, max_units=None):
    seconds = int(seconds)
    parts = []
    for short, name, size in UNITS:
        n, seconds = divmod(seconds, size)
        if n:
            parts.append(f"{n} {name}{'s' if n != 1 else ''}" if long else f"{n}{short}")
    if max_units:
        parts = parts[:max_units]
    return " ".join(parts) or ("0 seconds" if long else "0s")


def main(argv):
    long = "--long" in argv
    max_units = None
    if "--max-units" in argv:
        max_units = int(argv[argv.index("--max-units") + 1])
    args = [a for a in argv if not a.startswith("--") and not a.isdigit() or a == "-"]
    value = sys.stdin.read().strip() if "-" in args else [a for a in argv if a.isdigit()][0]
    print(fmt(value, long=long, max_units=max_units))


if __name__ == "__main__":
    main(sys.argv[1:])
