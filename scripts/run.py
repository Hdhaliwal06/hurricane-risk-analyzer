#!/usr/bin/env python3
"""Interactive runner for the Python hurricane risk analyzer."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "sample_hurricanes.csv"
sys.path.insert(0, str(ROOT / "src"))

from analyzer import analyze, format_summary, parse_location  # noqa: E402


def main() -> int:
    print("Historical Hurricane Risk Analyzer")
    print("----------------------------------")
    print("Enter a coastal city or latitude,longitude.")
    print("Examples: Miami, FL | New Orleans, LA | 29.9511,-90.0715\n")

    location = input("Where do you live? ").strip()
    radius_input = input("Search radius in miles [150]: ").strip()

    try:
        radius = float(radius_input or "150")
        lat, lon, label = parse_location(location)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1

    summary = analyze(DATA, lat, lon, radius, label)
    print(format_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
