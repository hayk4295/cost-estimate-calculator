"""Exercise the public CLI with real subprocesses and synthetic data."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SAMPLE = HERE / "month.example.json"


class EstimateCliTests(unittest.TestCase):
    def run_cli(self, path):
        return subprocess.run(
            [sys.executable, "-B", str(HERE / "estimate.py"), str(path)],
            text=True, capture_output=True, timeout=4, check=False,
        )

    def example(self):
        return json.loads(SAMPLE.read_text(encoding="utf-8"))

    def custom(self, data):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "input.json"
            path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
            return self.run_cli(path)

    def assert_bad(self, run, diagnostic):
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertIn(diagnostic, run.stderr)
        self.assertEqual(run.stdout, "")

    def test_sample_totals_deltas_and_budget(self):
        run = self.run_cli(SAMPLE)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["baseline"], "Always on")
        on, scheduled = report["scenarios"]
        self.assertEqual((on["total"], scheduled["total"], scheduled["delta_vs_first"]),
                         ("35.33", "17.57", "-17.76"))
        self.assertEqual(scheduled["charges_exact"]["requests"], "0.170")
        self.assertTrue(on["over_budget"])
        self.assertFalse(scheduled["over_budget"])

    def test_rounds_total_not_individual_components_and_equality_fits_budget(self):
        data = self.example()
        data["rates"] = dict(compute_per_instance_hour="0.005", storage_per_gb_month="0.005",
                             requests_per_1000="0.005")
        data["scenarios"] = [dict(name="Tiny", instance_hours="1", gb_months="1", requests="1000")]
        data["budget"] = "0.02"
        run = self.custom(data)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)["scenarios"][0]
        self.assertEqual(report["total"], "0.02")
        self.assertFalse(report["over_budget"])
        self.assertEqual(set(report["charges_exact"].values()), {"0.005"})

    def test_prorates_one_request_and_supports_no_budget(self):
        data = self.example()
        data["budget"] = None
        data["scenarios"][0].update(instance_hours="0", gb_months="0", requests="1")
        run = self.custom(data)
        self.assertEqual(run.returncode, 0, run.stderr)
        baseline = json.loads(run.stdout)["scenarios"][0]
        self.assertEqual(baseline["charges_exact"]["requests"], "0.000004")
        self.assertEqual(baseline["total"], "0.00")
        self.assertIsNone(baseline["over_budget"])

    def test_rejects_binary_float_and_fractional_request(self):
        data = self.example()
        data["rates"]["compute_per_instance_hour"] = 0.048
        self.assert_bad(self.custom(data), "compute_per_instance_hour")
        data = self.example()
        data["scenarios"][0]["requests"] = "2.5"
        self.assert_bad(self.custom(data), "whole number")

    def test_rejects_invalid_decimal_strings(self):
        for bad in ("NaN", "1e3", "-2", "1000000000000", "0.0000000000001"):
            with self.subTest(bad=bad):
                data = self.example()
                data["scenarios"][0]["gb_months"] = bad
                self.assert_bad(self.custom(data), "gb_months")

    def test_rejects_unknown_missing_and_duplicate_fields(self):
        data = self.example()
        data["rates"]["tax"] = "2"
        self.assert_bad(self.custom(data), "rates:")
        data = self.example()
        del data["scenarios"][0]["requests"]
        self.assert_bad(self.custom(data), "scenario:")
        self.assert_bad(self.custom('{"budget": "20", "budget": "30"}'), "duplicate field")

    def test_rejects_duplicate_scenario_names_and_fractional_cent_budget(self):
        data = self.example()
        data["scenarios"][1]["name"] = "always on"
        self.assert_bad(self.custom(data), "duplicate scenario name")
        data = self.example()
        data["budget"] = "30.001"
        self.assert_bad(self.custom(data), "two fractional digits")

    def test_maximum_input_stays_exact_through_final_rounding(self):
        data = self.example()
        limit = "999999999999.999999999999"
        data["rates"] = {key: limit for key in data["rates"]}
        data["scenarios"] = [dict(name="Large", instance_hours=limit, gb_months="0", requests="0")]
        run = self.custom(data)
        self.assertEqual(run.returncode, 0, run.stderr)
        value = json.loads(run.stdout)["scenarios"][0]
        self.assertEqual(value["charges_exact"]["instance_hours"],
                         "999999999999999999999998.000000000000000000000001")
        self.assertEqual(value["total"], "999999999999999999999998.00")


if __name__ == "__main__":
    unittest.main()
