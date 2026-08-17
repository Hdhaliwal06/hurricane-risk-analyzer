#!/usr/bin/env python3
"""Download and normalize NOAA IBTrACS North Atlantic hurricane tracks."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import pathlib
import tempfile
import urllib.request


PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "hurricanes.csv"
IBTRACS_NA_CSV = (
    "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/"
    "v04r01/access/csv/ibtracs.NA.list.v04r01.csv"
)


def category_from_wind(wind_knots: int) -> int:
    if wind_knots >= 137:
        return 5
    if wind_knots >= 113:
        return 4
    if wind_knots >= 96:
        return 3
    if wind_knots >= 83:
        return 2
    if wind_knots >= 64:
        return 1
    return 0


def parse_iso_date(value: str) -> tuple[int, int, int]:
    text = value.strip()
    if not text:
        raise ValueError("missing ISO_TIME")
    date = dt.datetime.fromisoformat(text.replace("Z", "")).date()
    return date.year, date.month, date.day


def pick_wind(row: dict[str, str]) -> int:
    for key in ("USA_WIND", "WMO_WIND"):
        value = row.get(key, "").strip()
        if value:
            return int(float(value))
    raise ValueError("missing wind")


def normalized_rows(source_path: pathlib.Path, since_year: int) -> list[dict[str, str | int | float]]:
    rows: list[dict[str, str | int | float]] = []
    seen = set()

    with source_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                year, month, day = parse_iso_date(row["ISO_TIME"])
                if year < since_year:
                    continue
                storm_id = row["SID"].strip()
                name = row["NAME"].strip() or "UNNAMED"
                lat = float(row["LAT"])
                lon = float(row["LON"])
                wind = pick_wind(row)
            except (KeyError, TypeError, ValueError):
                continue

            key = (storm_id, year, month, day, round(lat, 2), round(lon, 2), wind)
            if key in seen:
                continue
            seen.add(key)

            rows.append(
                {
                    "storm_id": storm_id,
                    "name": name,
                    "year": year,
                    "month": month,
                    "day": day,
                    "lat": lat,
                    "lon": lon,
                    "wind_knots": wind,
                    "category": category_from_wind(wind),
                }
            )

    rows.sort(key=lambda item: (item["year"], item["month"], item["day"], item["storm_id"]))
    return rows


def write_compact_csv(output_path: pathlib.Path, rows: list[dict[str, str | int | float]]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["storm_id", "name", "year", "month", "day", "lat", "lon", "wind_knots", "category"]

    with tempfile.NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output_path.parent, delete=False) as temp:
        temp_path = pathlib.Path(temp.name)
        writer = csv.DictWriter(temp, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    temp_path.replace(output_path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Refresh compact hurricane data from NOAA IBTrACS.")
    parser.add_argument("--url", default=IBTRACS_NA_CSV)
    parser.add_argument("--output", type=pathlib.Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--since", type=int, default=1980)
    return parser


def main() -> int:
    args = build_parser().parse_args()

    with tempfile.NamedTemporaryFile("wb", delete=False) as temp:
        raw_path = pathlib.Path(temp.name)
        with urllib.request.urlopen(args.url, timeout=90) as response:
            temp.write(response.read())

    rows = normalized_rows(raw_path, args.since)
    write_compact_csv(args.output, rows)
    raw_path.unlink(missing_ok=True)
    print(f"Wrote {len(rows)} track points to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
