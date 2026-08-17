from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analyzer import analyze, distance_miles, parse_location, render_html_report, risk_label  # noqa: E402


class AnalyzerTests(unittest.TestCase):
    def test_distance_is_zero_for_same_point(self):
        self.assertEqual(distance_miles(25.0, -80.0, 25.0, -80.0), 0.0)

    def test_parse_location_from_city_csv(self):
        lat, lon, label = parse_location("Key West, FL")
        self.assertAlmostEqual(lat, 24.5551)
        self.assertAlmostEqual(lon, -81.78)
        self.assertEqual(label, "Key West, FL")

    def test_parse_location_from_coordinates(self):
        lat, lon, label = parse_location("29.9511,-90.0715")
        self.assertAlmostEqual(lat, 29.9511)
        self.assertAlmostEqual(lon, -90.0715)
        self.assertEqual(label, "29.9511, -90.0715")

    def test_miami_sample_has_nearby_storms(self):
        summary = analyze(ROOT / "data" / "sample_hurricanes.csv", 25.7617, -80.1918, 150, "Miami, FL")
        self.assertGreaterEqual(len(summary.storms), 1)
        self.assertGreater(summary.risk_score, 0)

    def test_risk_label_thresholds(self):
        self.assertEqual(risk_label(5), "VERY LOW")
        self.assertEqual(risk_label(20), "LOW")
        self.assertEqual(risk_label(35), "MODERATE")
        self.assertEqual(risk_label(55), "ELEVATED")
        self.assertEqual(risk_label(80), "HIGH")

    def test_html_report_writes_file(self):
        summary = analyze(ROOT / "data" / "sample_hurricanes.csv", 25.7617, -80.1918, 150, "Miami, FL")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.html"
            render_html_report(summary, output)
            self.assertIn("Hurricane Risk Report", output.read_text())


if __name__ == "__main__":
    unittest.main()
