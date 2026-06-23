# Historical Hurricane Risk Analyzer

This is a small Python project that estimates historical hurricane risk for a
coastal location using a simplified storm-track CSV.

- `scripts/run.py` asks where the user lives and prints an interactive report.
- `src/analyzer.py` parses storm-track CSV data, finds storms that passed near
  the location, and formats the historical risk summary.
- `data/sample_hurricanes.csv` contains a compact sample dataset so the project
  runs without downloading anything.

## Quick Start

```bash
python3 scripts/run.py
```

Example inputs:

```text
Miami, FL
New Orleans, LA
Charleston, SC
29.9511,-90.0715
```

## Command Line Mode

You can also call the analyzer module directly:

```bash
python3 src/analyzer.py data/sample_hurricanes.csv 25.7617 -80.1918 150 --label "Miami, FL"
```

The final number is the search radius in miles.

## What It Reports

For the entered location, the analyzer prints:

- number of historical nearby storms
- strongest nearby storm
- closest pass
- most active month
- a simple low/moderate/high risk label
- a list of historical hurricanes that passed within the search radius

## Use A Larger NOAA / IBTrACS Dataset

This repo uses a small CSV with these simplified columns:

```csv
storm_id,name,year,month,day,lat,lon,wind_knots,category
```

To use a larger dataset, export or transform IBTrACS data into that format and
run:

```bash
python3 src/analyzer.py data/your_tracks.csv 25.7617 -80.1918 150 --label "Miami, FL"
```

## Project Structure

```text
.
├── README.md
├── data/
│   └── sample_hurricanes.csv
├── scripts/
│   └── run.py
└── src/
    └── analyzer.py
```
# hurricane-risk-analyzer
