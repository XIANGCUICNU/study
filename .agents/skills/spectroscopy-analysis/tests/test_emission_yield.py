import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "emission_yield.py"


class EmissionYieldCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(SKILL / "examples", self.root / "input")
        self.config_file = self.root / "input" / "synthetic-uc.json"
        self.config = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.out = self.root / "out"

    def run_cli(self):
        self.config_file.write_text(json.dumps(self.config), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--config", str(self.config_file), "--out-dir", str(self.out)],
            capture_output=True, text=True, cwd=self.root, check=False,
        )

    def report(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        ET.parse(self.out / "emission.svg")
        return json.loads((self.out / "yield.json").read_text(encoding="utf-8"))

    def assert_rejected(self, message):
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn(message, result.stderr)
        self.assertFalse(self.out.exists())

    def test_uc_golden_entry_point_and_provenance(self):
        report = self.report()
        # Areas of baseline-corrected triangles: 40 * 20 / 2 and 40 * 80 / 2.
        self.assertAlmostEqual(report["sample"]["integrated_photon_signal"], 400)
        self.assertAlmostEqual(report["reference"]["integrated_photon_signal"], 1600)
        self.assertAlmostEqual(report["yield"]["reported_percent"], 20)
        self.assertAlmostEqual(report["yield"]["rescaled_percent_100_percent_limit"], 40)
        sample = self.config_file.parent / self.config["sample"]["file"]
        self.assertEqual(report["sample"]["sha256"], hashlib.sha256(sample.read_bytes()).hexdigest())
        self.assertEqual(report["config_sha256"], hashlib.sha256(self.config_file.read_bytes()).hexdigest())
        self.assertEqual(report["sample"]["baseline"]["window_nm"], [480, 490])

    def test_rescaled_uc_requested(self):
        self.config["report_uc_convention"] = "100_percent_rescaled"
        self.assertAlmostEqual(self.report()["yield"]["reported_percent"], 40)

    def test_rel_plqy_corrections_and_off_grid_window(self):
        self.config["measurement"] = "plqy"
        self.config["sample"]["integration_nm"] = [495, 535]
        # Only the right off-grid triangular tail (12.5 units) is excluded.
        self.config["sample"]["absorbance_at_excitation"] = 0.2
        self.config["sample"]["refractive_index"] = 1.4
        self.config["sample"]["incident_photon_exposure_relative"] = 2
        self.config["refractive_index_correction"] = "relative_solution_n_squared"
        factor = ((1-10**-0.3)/(1-10**-0.2)) * (1.4/1.496)**2 / 2
        self.assertAlmostEqual(self.report()["yield"]["photon_fraction"], 0.8 * 387.5/1600 * factor)

    def test_missing_convention(self):
        del self.config["report_uc_convention"]
        self.assert_rejected("report_uc_convention")

    def test_missing_reference_absorbance(self):
        del self.config["reference"]["absorbance_at_excitation"]
        self.assert_rejected("absorbance_at_excitation")

    def test_outside_coverage(self):
        self.config["sample"]["integration_nm"] = [500, 580]
        self.assert_rejected("outside measured coverage")

    def test_leakage(self):
        self.config["excitation_nm"] = 520
        self.assert_rejected("contains the excitation wavelength")

    def test_unphysical_yield(self):
        self.config["sample"]["incident_photon_exposure_relative"] = 0.1
        self.assert_rejected("outside (0, 0.5]")

    def test_refuses_overwrite(self):
        self.report()
        blob = (self.out / "yield.json").read_bytes()
        self.config["conditions"] = "Changed"
        resp = self.run_cli()
        self.assertEqual(resp.returncode, 2)
        self.assertEqual((self.out / "yield.json").read_bytes(), blob)


if __name__ == "__main__":
    unittest.main()
