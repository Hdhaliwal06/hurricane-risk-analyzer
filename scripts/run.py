#!/usr/bin/env python3
"""Interactive runner for the Python hurricane risk analyzer."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FULL_DATA = ROOT / "data" / "hurricanes.csv"
SAMPLE_DATA = ROOT / "data" / "sample_hurricanes.csv"
sys.path.insert(0, str(ROOT / "src"))

from analyzer import analyze, format_summary, parse_location, render_html_report  # noqa: E402


def main() -> int:
    print("Historical Hurricane Risk Analyzer")
    print("----------------------------------")
    print("Enter a coastal city or latitude,longitude.")
    print("Examples: Miami, FL | New Orleans, LA | 29.9511,-90.0715\n")

    data_file = FULL_DATA if FULL_DATA.exists() else SAMPLE_DATA
    location = input("Where do you live? ").strip()
    radius_input = input("Search radius in miles [150]: ").strip()
    report_input = input("Write an HTML report? [y/N]: ").strip().lower()

    try:
        radius = float(radius_input or "150")
        lat, lon, label = parse_location(location)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1

    summary = analyze(data_file, lat, lon, radius, label)
    print(format_summary(summary))

    if report_input in {"y", "yes"}:
        output = ROOT / "reports" / f"{label.lower().replace(' ', '_').replace(',', '')}_risk.html"
        render_html_report(summary, output)
        print(f"\nWrote HTML report: {output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
