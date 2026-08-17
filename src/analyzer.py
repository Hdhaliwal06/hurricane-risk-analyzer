"""Historical hurricane risk analysis utilities."""

from __future__ import annotations

import argparse
import csv
import html
import math
import os
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


EARTH_RADIUS_MILES = 3958.8
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CITY_FILE = PROJECT_ROOT / "data" / "cities.csv"
DEFAULT_FULL_DATA = PROJECT_ROOT / "data" / "hurricanes.csv"
DEFAULT_SAMPLE_DATA = PROJECT_ROOT / "data" / "sample_hurricanes.csv"

FALLBACK_CITY_COORDS = {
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
    nearby_points: int = 1


@dataclass(frozen=True)
class RiskSummary:
    location_label: str
    lat: float
    lon: float
    radius: float
    storms: tuple[StormSummary, ...]
    peak_month: int
    strongest_storm: StormSummary | None
    risk_score: float
    score_parts: dict[str, float]
    storms_by_month: dict[int, int]
    storms_by_decade: dict[int, int]
    category_counts: dict[int, int]
    data_file: Path


def default_data_file() -> Path:
    if DEFAULT_FULL_DATA.exists():
        return DEFAULT_FULL_DATA
    return DEFAULT_SAMPLE_DATA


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


def load_city_coords(city_file: Path = DEFAULT_CITY_FILE) -> dict[str, tuple[float, float]]:
    cities = dict(FALLBACK_CITY_COORDS)
    if not city_file.exists():
        return cities

    with city_file.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                city = row["city"].strip()
                state = row["state"].strip()
                lat = float(row["lat"])
                lon = float(row["lon"])
            except (KeyError, TypeError, ValueError):
                continue

            city_key = city.lower()
            cities[city_key] = (lat, lon)
            if state:
                cities[f"{city_key}, {state.lower()}"] = (lat, lon)

    return cities


def parse_location(raw: str, cities: dict[str, tuple[float, float]] | None = None) -> tuple[float, float, str]:
    text = raw.strip()
    key = text.lower()
    city_coords = cities or load_city_coords()

    if key in city_coords:
        lat, lon = city_coords[key]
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

    known = ", ".join(sorted(city_coords)[:30])
    raise ValueError(
        "I do not know that city yet. Try latitude/longitude, or add it to data/cities.csv.\n"
        f"Examples I know: {known}"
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


def risk_label(score: float) -> str:
    if score >= 70:
        return "HIGH"
    if score >= 45:
        return "ELEVATED"
    if score >= 25:
        return "MODERATE"
    if score >= 10:
        return "LOW"
    return "VERY LOW"


def read_track_points(csv_path: Path) -> Iterable[TrackPoint]:
    with csv_path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                yield TrackPoint(
                    storm_id=row["storm_id"].strip(),
                    name=row["name"].strip() or "UNNAMED",
                    year=int(row["year"]),
                    month=int(row["month"]),
                    day=int(row["day"]),
                    lat=float(row["lat"]),
                    lon=float(row["lon"]),
                    wind_knots=int(float(row["wind_knots"])),
                    category=int(row["category"]),
                )
            except (KeyError, TypeError, ValueError):
                continue


def calculate_score(storms: tuple[StormSummary, ...], radius: float) -> tuple[float, dict[str, float]]:
    if not storms:
        return 0.0, {"frequency": 0.0, "intensity": 0.0, "proximity": 0.0, "recency": 0.0}

    frequency = min(len(storms) * 5.0, 35.0)
    intensity = min(max(storm.best_category for storm in storms) * 8.0, 35.0)
    closest = min(storm.closest_distance for storm in storms)
    proximity = max(0.0, 20.0 * (1.0 - min(closest / radius, 1.0)))
    latest_year = max(storm.year for storm in storms)
    recency = max(0.0, 10.0 - max(0, 2026 - latest_year) * 0.5)

    parts = {
        "frequency": frequency,
        "intensity": intensity,
        "proximity": proximity,
        "recency": recency,
    }
    return min(sum(parts.values()), 100.0), parts


def analyze(
    csv_path: Path,
    lat: float,
    lon: float,
    radius: float,
    location_label: str = "selected location",
) -> RiskSummary:
    summaries: dict[str, StormSummary] = {}
    storm_months: dict[str, int] = {}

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
            storm_months[point.storm_id] = point.month
            continue

        summary.nearby_points += 1
        if point.wind_knots > summary.best_wind:
            summary.best_wind = point.wind_knots
            summary.best_category = point.category
        if distance < summary.closest_distance:
            summary.closest_distance = distance
        if point.month < storm_months.get(point.storm_id, point.month):
            storm_months[point.storm_id] = point.month
            summary.month = point.month

    storms = tuple(
        sorted(summaries.values(), key=lambda storm: (storm.closest_distance, -storm.best_wind))
    )
    strongest = max(storms, key=lambda storm: storm.best_wind, default=None)
    month_counter = Counter(storm.month for storm in storms if 1 <= storm.month <= 12)
    decade_counter = Counter((storm.year // 10) * 10 for storm in storms)
    category_counter = Counter(storm.best_category for storm in storms)
    peak_month = month_counter.most_common(1)[0][0] if month_counter else 0
    risk_score, score_parts = calculate_score(storms, radius)

    return RiskSummary(
        location_label=location_label,
        lat=lat,
        lon=lon,
        radius=radius,
        storms=storms,
        peak_month=peak_month,
        strongest_storm=strongest,
        risk_score=risk_score,
        score_parts=score_parts,
        storms_by_month=dict(month_counter),
        storms_by_decade=dict(decade_counter),
        category_counts=dict(category_counter),
        data_file=csv_path,
    )


def format_summary(summary: RiskSummary) -> str:
    lines = [
        "",
        "Historical Hurricane Risk Profile",
        "=================================",
        f"Location: {summary.location_label} ({summary.lat:.4f}, {summary.lon:.4f})",
        f"Data file: {summary.data_file}",
        f"Search radius: {summary.radius:.0f} miles",
        f"Nearby historical storms: {len(summary.storms)}",
        f"Risk score: {summary.risk_score:.1f}/100 ({risk_label(summary.risk_score)})",
        (
            "Score drivers: "
            f"frequency {summary.score_parts['frequency']:.1f}, "
            f"intensity {summary.score_parts['intensity']:.1f}, "
            f"proximity {summary.score_parts['proximity']:.1f}, "
            f"recency {summary.score_parts['recency']:.1f}"
        ),
    ]

    if not summary.storms:
        lines.extend(
            [
                "",
                "No storms passed within this radius. Try a larger radius or a fuller dataset.",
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
            f"{'Storm ID':<14} {'Name':<12} {'Year':<6} {'Distance':<10} {'Cat':<5} {'Wind':<7}",
            "--------------------------------------------------------------",
        ]
    )

    for storm in summary.storms[:20]:
        lines.append(
            f"{storm.storm_id:<14} {storm.name:<12} {storm.year:<6d} "
            f"{storm.closest_distance:<10.1f} {storm.best_category:<5d} {storm.best_wind:<7d}"
        )
    if len(summary.storms) > 20:
        lines.append(f"... and {len(summary.storms) - 20} more storms")

    return "\n".join(lines)


def bar_chart_svg(values: dict[int, int], labels: dict[int, str], title: str) -> str:
    width = 720
    height = 260
    margin = 40
    plot_width = width - margin * 2
    plot_height = 160
    keys = sorted(values)
    max_value = max(values.values(), default=1)
    bar_gap = 6
    bar_width = max(10, (plot_width - bar_gap * max(len(keys) - 1, 0)) / max(len(keys), 1))
    bars = []

    for index, key in enumerate(keys):
        value = values[key]
        bar_height = 0 if max_value == 0 else (value / max_value) * plot_height
        x = margin + index * (bar_width + bar_gap)
        y = margin + plot_height - bar_height
        label = labels.get(key, str(key))
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{bar_height:.1f}" fill="#1f7a8c" />'
            f'<text x="{x + bar_width / 2:.1f}" y="{margin + plot_height + 22}" text-anchor="middle" font-size="11">{html.escape(label)}</text>'
            f'<text x="{x + bar_width / 2:.1f}" y="{y - 6:.1f}" text-anchor="middle" font-size="11">{value}</text>'
        )

    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">'
        f'<text x="{margin}" y="24" font-size="18" font-weight="700">{html.escape(title)}</text>'
        f'<line x1="{margin}" y1="{margin + plot_height}" x2="{width - margin}" y2="{margin + plot_height}" stroke="#334" />'
        + "".join(bars)
        + "</svg>"
    )


def render_html_report(summary: RiskSummary, output_path: Path) -> None:
    month_labels = {month: month_name(month)[:3] for month in range(1, 13)}
    month_values = {month: summary.storms_by_month.get(month, 0) for month in range(1, 13)}
    category_values = {cat: summary.category_counts.get(cat, 0) for cat in range(0, 6)}
    category_labels = {cat: f"C{cat}" if cat else "TS" for cat in range(0, 6)}
    decade_values = dict(sorted(summary.storms_by_decade.items()))
    decade_labels = {decade: str(decade) for decade in decade_values}

    rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(storm.storm_id)}</td>"
        f"<td>{html.escape(storm.name)}</td>"
        f"<td>{storm.year}</td>"
        f"<td>{storm.closest_distance:.1f}</td>"
        f"<td>{storm.best_category}</td>"
        f"<td>{storm.best_wind}</td>"
        "</tr>"
        for storm in summary.storms[:30]
    )

    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hurricane Risk Report - {html.escape(summary.location_label)}</title>
  <style>
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #172026; background: #f6f8f9; }}
    main {{ max-width: 980px; margin: 0 auto; padding: 32px 20px 48px; }}
    header {{ border-bottom: 4px solid #1f7a8c; padding-bottom: 18px; margin-bottom: 24px; }}
    h1 {{ margin: 0 0 8px; font-size: 32px; }}
    h2 {{ margin-top: 32px; }}
    .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }}
    .metric {{ background: white; border: 1px solid #d7e0e5; padding: 14px; border-radius: 6px; }}
    .metric strong {{ display: block; font-size: 24px; color: #0b3954; }}
    .charts {{ display: grid; gap: 18px; }}
    svg {{ width: 100%; height: auto; background: white; border: 1px solid #d7e0e5; border-radius: 6px; }}
    table {{ width: 100%; border-collapse: collapse; background: white; }}
    th, td {{ border-bottom: 1px solid #d7e0e5; padding: 9px; text-align: left; }}
    th {{ background: #eaf1f4; }}
  </style>
</head>
<body>
<main>
  <header>
    <h1>Hurricane Risk Report</h1>
    <div>{html.escape(summary.location_label)} ({summary.lat:.4f}, {summary.lon:.4f})</div>
    <div>Radius: {summary.radius:.0f} miles | Source file: {html.escape(str(summary.data_file))}</div>
  </header>
  <section class="metrics">
    <div class="metric"><span>Risk Score</span><strong>{summary.risk_score:.1f}/100</strong>{risk_label(summary.risk_score)}</div>
    <div class="metric"><span>Nearby Storms</span><strong>{len(summary.storms)}</strong>historical matches</div>
    <div class="metric"><span>Peak Month</span><strong>{month_name(summary.peak_month)}</strong>nearby activity</div>
    <div class="metric"><span>Strongest</span><strong>{html.escape(summary.strongest_storm.name if summary.strongest_storm else "None")}</strong>{summary.strongest_storm.year if summary.strongest_storm else ""}</div>
  </section>
  <section class="charts">
    <h2>Storm Patterns</h2>
    {bar_chart_svg(month_values, month_labels, "Storms by Month")}
    {bar_chart_svg(category_values, category_labels, "Storms by Peak Category")}
    {bar_chart_svg(decade_values, decade_labels, "Storms by Decade")}
  </section>
  <section>
    <h2>Closest Storms</h2>
    <table>
      <thead><tr><th>ID</th><th>Name</th><th>Year</th><th>Miles</th><th>Category</th><th>Wind kt</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </section>
</main>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(document, encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Analyze historical hurricane tracks near a location.")
    parser.add_argument("legacy_csv_file", nargs="?", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("legacy_latitude", nargs="?", type=float, help=argparse.SUPPRESS)
    parser.add_argument("legacy_longitude", nargs="?", type=float, help=argparse.SUPPRESS)
    parser.add_argument("legacy_radius", nargs="?", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--data", type=Path, default=default_data_file())
    parser.add_argument("--location")
    parser.add_argument("--lat", type=float)
    parser.add_argument("--lon", type=float)
    parser.add_argument("--radius", type=float, default=150.0)
    parser.add_argument("--label", default=os.environ.get("LOCATION_LABEL"))
    parser.add_argument("--html-report", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.legacy_csv_file and args.legacy_latitude is not None and args.legacy_longitude is not None:
        data = args.legacy_csv_file
        lat = args.legacy_latitude
        lon = args.legacy_longitude
        radius = args.legacy_radius if args.legacy_radius is not None else args.radius
        label = args.label or "selected location"
    elif args.location:
        lat, lon, label = parse_location(args.location)
        data = args.data
        radius = args.radius
    elif args.lat is not None and args.lon is not None:
        lat = args.lat
        lon = args.lon
        label = args.label or f"{lat:.4f}, {lon:.4f}"
        data = args.data
        radius = args.radius
    else:
        raise SystemExit("Provide --location, or provide --lat and --lon.")

    summary = analyze(data, lat, lon, radius, label)
    print(format_summary(summary))
    if args.html_report:
        render_html_report(summary, args.html_report)
        print(f"\nWrote HTML report: {args.html_report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
