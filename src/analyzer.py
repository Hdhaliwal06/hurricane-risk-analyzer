"""Historical hurricane risk analysis utilities."""

from __future__ import annotations

import argparse
import csv
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


EARTH_RADIUS_MILES = 3958.8

CITY_COORDS = {
    "miami": (25.7617, -80.1918),
    "miami, fl": (25.7617, -80.1918),
    "new orleans": (29.9511, -90.0715),
    "new orleans, la": (29.9511, -90.0715),
    "houston": (29.7604, -95.3698),
    "houston, tx": (29.7604, -95.3698),
    "tampa": (27.9506, -82.4572),
    "tampa, fl": (27.9506, -82.4572),
    "charleston": (32.7765, -79.9311),
    "charleston, sc": (32.7765, -79.9311),
    "wilmington": (34.2104, -77.8868),
    "wilmington, nc": (34.2104, -77.8868),
    "outer banks": (35.5585, -75.4665),
    "norfolk": (36.8508, -76.2859),
    "norfolk, va": (36.8508, -76.2859),
    "savannah": (32.0809, -81.0912),
    "savannah, ga": (32.0809, -81.0912),
    "jacksonville": (30.3322, -81.6557),
    "jacksonville, fl": (30.3322, -81.6557),
}


@dataclass(frozen=True)
class TrackPoint:
    storm_id: str
    name: str
    year: int
    month: int
    day: int
    lat: float
    lon: float
    wind_knots: int
    category: int


@dataclass
class StormSummary:
    storm_id: str
    name: str
    year: int
    month: int
    best_wind: int
    best_category: int
    closest_distance: float


@dataclass(frozen=True)
class RiskSummary:
    location_label: str
    lat: float
    lon: float
    radius: float
    storms: tuple[StormSummary, ...]
    peak_month: int
    strongest_storm: StormSummary | None


def distance_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    rlat1 = math.radians(lat1)
    rlat2 = math.radians(lat2)

    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_MILES * c


def parse_location(raw: str) -> tuple[float, float, str]:
    text = raw.strip()
    key = text.lower()

    if key in CITY_COORDS:
        lat, lon = CITY_COORDS[key]
        return lat, lon, text

    if "," in text:
        left, right = [part.strip() for part in text.split(",", 1)]
        try:
            lat = float(left)
            lon = float(right)
        except ValueError:
            pass
        else:
            return lat, lon, f"{lat:.4f}, {lon:.4f}"

    known = ", ".join(sorted(CITY_COORDS))
    raise ValueError(
        "I do not know that city yet. Try latitude/longitude, or one of:\n"
        f"{known}"
    )


def month_name(month: int) -> str:
    names = (
        "Unknown",
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    )
    if month < 1 or month > 12:
        return names[0]
    return names[month]


def risk_label(storm_count: int) -> str:
    if storm_count >= 8:
        return "HIGH"
    if storm_count >= 3:
        return "MODERATE"
    if storm_count >= 1:
        return "LOW"
    return "VERY LOW"


def read_track_points(csv_path: Path) -> Iterable[TrackPoint]:
    with csv_path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                yield TrackPoint(
                    storm_id=row["storm_id"].strip(),
                    name=row["name"].strip(),
                    year=int(row["year"]),
                    month=int(row["month"]),
                    day=int(row["day"]),
                    lat=float(row["lat"]),
                    lon=float(row["lon"]),
                    wind_knots=int(row["wind_knots"]),
                    category=int(row["category"]),
                )
            except (KeyError, TypeError, ValueError):
                continue


def analyze(
    csv_path: Path,
    lat: float,
    lon: float,
    radius: float,
    location_label: str = "selected location",
) -> RiskSummary:
    summaries: dict[str, StormSummary] = {}
    month_counts = [0] * 13

    for point in read_track_points(csv_path):
        distance = distance_miles(lat, lon, point.lat, point.lon)
        if distance > radius:
            continue

        summary = summaries.get(point.storm_id)
        if summary is None:
            summaries[point.storm_id] = StormSummary(
                storm_id=point.storm_id,
                name=point.name,
                year=point.year,
                month=point.month,
                best_wind=point.wind_knots,
                best_category=point.category,
                closest_distance=distance,
            )
            if 1 <= point.month <= 12:
                month_counts[point.month] += 1
            continue

        if point.wind_knots > summary.best_wind:
            summary.best_wind = point.wind_knots
            summary.best_category = point.category
        if distance < summary.closest_distance:
            summary.closest_distance = distance

    storms = tuple(
        sorted(summaries.values(), key=lambda storm: (storm.closest_distance, -storm.best_wind))
    )
    strongest = max(storms, key=lambda storm: storm.best_wind, default=None)
    peak_month = max(range(1, 13), key=lambda month: month_counts[month], default=0)
    if month_counts[peak_month] == 0:
        peak_month = 0

    return RiskSummary(
        location_label=location_label,
        lat=lat,
        lon=lon,
        radius=radius,
        storms=storms,
        peak_month=peak_month,
        strongest_storm=strongest,
    )


def format_summary(summary: RiskSummary) -> str:
    lines = [
        "",
        "Historical Hurricane Risk Summary",
        "=================================",
        f"Location: {summary.location_label} ({summary.lat:.4f}, {summary.lon:.4f})",
        f"Search radius: {summary.radius:.0f} miles",
        f"Nearby historical storms: {len(summary.storms)}",
        f"Risk rating: {risk_label(len(summary.storms))}",
    ]

    if not summary.storms:
        lines.extend(
            [
                "",
                "No sample storms passed within this radius. Try a larger radius or a fuller dataset.",
            ]
        )
        return "\n".join(lines)

    closest = summary.storms[0]
    strongest = summary.strongest_storm
    lines.extend(
        [
            f"Peak nearby month: {month_name(summary.peak_month)}",
            f"Closest pass: {closest.name} {closest.year}, {closest.closest_distance:.1f} miles away",
        ]
    )

    if strongest is not None:
        lines.append(
            "Strongest nearby storm: "
            f"{strongest.name} {strongest.year}, Category {strongest.best_category}, "
            f"{strongest.best_wind} kt winds"
        )

    lines.extend(
        [
            "",
            f"Historical storms within {summary.radius:.0f} miles:",
            f"{'Storm ID':<12} {'Name':<10} {'Year':<6} {'Distance':<10} {'Cat':<8} {'Wind':<10}",
            "------------------------------------------------------------",
        ]
    )

    for storm in summary.storms:
        lines.append(
            f"{storm.storm_id:<12} {storm.name:<10} {storm.year:<6d} "
            f"{storm.closest_distance:<10.1f} {storm.best_category:<8d} {storm.best_wind:<10d}"
        )

    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Analyze historical hurricane tracks near a location."
    )
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("latitude", type=float)
    parser.add_argument("longitude", type=float)
    parser.add_argument("radius_miles", type=float)
    parser.add_argument("--label", default=os.environ.get("LOCATION_LABEL", "selected location"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    summary = analyze(
        args.csv_file,
        args.latitude,
        args.longitude,
        args.radius_miles,
        args.label,
    )
    print(format_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
