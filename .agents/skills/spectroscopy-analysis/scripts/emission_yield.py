#!/usr/bin/env python3
"""Relative PLQY or TTA-UC photon yield from calibrated emission-density CSVs."""

import argparse
import csv
import hashlib
import io
import json
import math
import sys
from pathlib import Path

VERSION = 1


def number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


def positive(value, label):
    result = number(value, label)
    if result <= 0:
        raise ValueError(f"{label} must be positive")
    return result


def read_spectrum(path):
    raw = path.read_bytes()
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if next(reader, None) != ["wavelength_nm", "photon_intensity_per_nm"]:
        raise ValueError(f"{path.name}: expected wavelength_nm,photon_intensity_per_nm")
    points = []
    for line, row in enumerate(reader, 2):
        if len(row) != 2:
            raise ValueError(f"{path.name}:{line}: expected two numeric columns")
        x, y = (float(v) for v in row)
        points.append((positive(x, f"{path.name}:{line} wavelength"), number(y, f"{path.name}:{line} intensity")))
    points.sort()
    if len(points) < 2 or any(a[0] == b[0] for a, b in zip(points, points[1:])):
        raise ValueError(f"{path.name}: expected at least two points with unique wavelengths")
    return points, hashlib.sha256(raw).hexdigest()


def window(value, name):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{name} must be a two-element array")
    lo, hi = [positive(x, name) for x in value]
    if lo >= hi:
        raise ValueError(f"{name} endpoints must be strictly increasing")
    return lo, hi


def clip(points, lo, hi):
    if lo < points[0][0] or hi > points[-1][0]:
        raise ValueError("integration or baseline window is outside measured coverage")
    def at(x):
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            if xa <= x <= xb:
                return ya + (yb - ya) * (x - xa) / (xb - xa)
        raise ValueError("window edge is outside measured coverage")
    return [(lo, at(lo)), *((x, y) for x, y in points if lo < x < hi), (hi, at(hi))]


def integral(points):
    return math.fsum((b[0] - a[0]) * (b[1] + a[1]) / 2 for a, b in zip(points, points[1:]))


def spectrum(entry, root, role):
    path = root / entry["file"]
    points, digest = read_spectrum(path)
    lo, hi = window(entry["integration_nm"], f"{role}.integration_nm")
    baseline = entry["baseline"]
    method = baseline["method"]
    baseline_value = 0.0
    baseline_report = {"method": method}
    if method == "constant_from_window":
        a, b = window(baseline["window_nm"], f"{role}.baseline.window_nm")
        if a < hi and b > lo:
            raise ValueError(f"{role}: baseline and integration windows must not overlap")
        if sum(a <= x <= b for x, _ in points) < 2:
            raise ValueError(f"{role}: baseline window requires at least two measured points")
        baseline_value = integral(clip(points, a, b)) / (b - a)
        baseline_report["window_nm"] = [a, b]
    elif method != "none_already_corrected":
        raise ValueError(f"{role}: unsupported baseline method")
    baseline_report["subtracted_photon_intensity_per_nm"] = baseline_value
    if sum(lo <= x <= hi for x, _ in points) < 2:
        raise ValueError(f"{role}: integration window requires at least two measured points")
    selected = [(x, y - baseline_value) for x, y in clip(points, lo, hi)]
    area = positive(integral(selected), f"{role} integrated emission")
    absorbance = positive(entry["absorbance_at_excitation"], f"{role} absorbance")
    refractive_index = positive(entry["refractive_index"], f"{role} refractive index")
    incident = positive(entry["incident_photon_exposure_relative"], f"{role} incident photon exposure")
    return {
        "file": entry["file"], "sha256": digest, "measured_points": len(points),
        "integration_nm": [lo, hi], "baseline": baseline_report,
        "integrated_photon_signal": area,
        "negative_corrected_measured_points": sum(y < baseline_value for x, y in points if lo <= x <= hi),
        "absorbance_at_excitation": absorbance,
        "absorbed_fraction": -math.expm1(-math.log(10) * absorbance),
        "refractive_index": refractive_index,
        "incident_photon_exposure_relative": incident,
    }, selected


def calculate(config, root):
    if type(config["schema_version"]) is not int or config["schema_version"] != VERSION:
        raise ValueError("unsupported configuration schema_version")
    kind = config["measurement"]
    if kind not in ("plqy", "tta_uc"):
        raise ValueError("measurement must be plqy or tta_uc")
    if config["signal_basis"] != "response_corrected_photon_density_per_nm":
        raise ValueError("require response-corrected photon density; do not input radiant power or normalized spectra")
    if config["matched_collection_geometry_and_scale"] is not True:
        raise ValueError("require matched collection geometry and measurement scale")
    if config["excitation_leakage_excluded"] is not True:
        raise ValueError("exclude excitation leakage for both spectra before integrating")
    exc = positive(config["excitation_nm"], "excitation_nm")
    reference_yield = positive(config["reference_plqy_fraction"], "reference_plqy_fraction")
    if reference_yield > 1:
        raise ValueError("reference_plqy_fraction must be a fraction, not a percentage")
    sample, sp = spectrum(config["sample"], root, "sample")
    reference, rp = spectrum(config["reference"], root, "reference")
    if any(row["integration_nm"][0] <= exc <= row["integration_nm"][1] for row in (sample, reference)):
        raise ValueError("an integration window contains the excitation wavelength")
    conditions = config["conditions"]
    if not isinstance(conditions, str) or not conditions.strip():
        raise ValueError("conditions must identify the measurement conditions")
    correction = config["refractive_index_correction"]
    ns, nr = sample["refractive_index"], reference["refractive_index"]
    if correction == "same_medium":
        if not math.isclose(ns, nr, rel_tol=0, abs_tol=1e-9):
            raise ValueError("same_medium requires equal refractive indices")
        factor = 1.0
    elif correction == "relative_solution_n_squared":
        factor = (ns / nr) ** 2
    else:
        raise ValueError("select same_medium or relative_solution_n_squared explicitly")
    # This computes yield at the supplied exposure, not a power-independent UC constant.
    value = (reference_yield * sample["integrated_photon_signal"] / reference["integrated_photon_signal"]
             * reference["absorbed_fraction"] / sample["absorbed_fraction"]
             * reference["incident_photon_exposure_relative"] / sample["incident_photon_exposure_relative"]
             * factor)
    limit = 0.5 if kind == "tta_uc" else 1.0
    if not math.isfinite(value) or value > limit + 1e-10 or value <= 0:
        raise ValueError(f"calculated photon yield is outside (0, {limit}]; check inputs and calibration")
    value = min(value, limit)
    report = {
        "schema_version": VERSION, "measurement": kind, "excitation_nm": exc, "conditions": conditions,
        "signal_basis": config["signal_basis"], "matched_collection_geometry_and_scale": True,
        "excitation_leakage_excluded": True, "reference_plqy_fraction": reference_yield,
        "refractive_index_correction": correction, "refractive_index_factor": factor,
        "integration_method": "trapezoidal_with_linear_interpolation_at_window_edges",
        "sample": sample, "reference": reference,
        "warnings": ["Relative estimate; uncertainty is not propagated. Verify spectrum coverage, reabsorption and calibration.",
                     "Windows and baseline model are supplied by the analyst; the script does not detect leakage or validate mechanism."],
    }
    if kind == "tta_uc":
        irradiance = positive(config["sample_excitation_irradiance_mw_cm2"], "sample_excitation_irradiance_mw_cm2")
        convention = config["report_uc_convention"]
        if convention not in ("50_percent_limit", "100_percent_rescaled"):
            raise ValueError("specify a TTA-UC reporting convention")
        report["sample_excitation_irradiance_mw_cm2"] = irradiance
        report["warnings"].append("The result applies at the recorded irradiance; this script does not infer a power threshold.")
        report["yield"] = {
            "photon_fraction_50_percent_limit": value,
            "photon_percent_50_percent_limit": 100 * value,
            "rescaled_fraction_100_percent_limit": 2 * value,
            "rescaled_percent_100_percent_limit": 200 * value,
            "reported_convention": convention,
            "reported_percent": value * (100 if convention == "50_percent_limit" else 200),
        }
    else:
        report["yield"] = {"photon_fraction": value, "percent": 100 * value}
    return report, sp, rp


def plot_svg(sample, reference):
    points = sample + reference
    xmin, xmax = min(x for x, _ in points), max(x for x, _ in points)
    ymin, ymax = min(0, min(y for _, y in points)), max(y for _, y in points)
    def xy(x, y):
        return 105 + 635 * (x - xmin) / (xmax - xmin), 355 - 280 * (y - ymin) / (ymax - ymin)
    def poly(series, color):
        values = " ".join(f"{a:.3f},{b:.3f}" for a, b in (xy(x, y) for x, y in series))
        return f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{values}"/>'
    els = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 430" role="img">',
           '<title>Baseline-corrected emission over the two integration windows</title>',
           '<rect width="800" height="430" fill="white"/>',
           '<g font-family="sans-serif" font-size="13" fill="#222">',
           '<text x="105" y="30" font-size="17">Baseline-corrected emission (integrated windows)</text>',
           '<text x="105" y="52" fill="#1557a3">Sample</text>',
           '<text x="185" y="52" fill="#a83233">Reference</text>',
           '<path d="M105 75V355H740" fill="none" stroke="#333"/>']
    for i in range(5):
        x, y = xmin + i*(xmax-xmin)/4, ymin + i*(ymax-ymin)/4
        px, py = xy(x, y)
        els += [f'<text x="{px:.3f}" y="377" text-anchor="middle">{x:.5g}</text>',
                f'<text x="97" y="{py+4:.3f}" text-anchor="end">{y:.4g}</text>']
    els += ['<text x="420" y="409" text-anchor="middle">Wavelength (nm)</text>',
            '<text transform="translate(26 222) rotate(-90)" text-anchor="middle">Photon signal density (relative units/nm)</text>',
            poly(sample, "#1557a3"), poly(reference, "#a83233"), '</g></svg>']
    return "\n".join(els) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path, help="new directory; existing outputs are never overwritten")
    args = parser.parse_args()
    try:
        raw = args.config.read_bytes()
        config = json.loads(raw)
        report, sample, reference = calculate(config, args.config.parent)
        report["config_sha256"] = hashlib.sha256(raw).hexdigest()
        report["python_version"] = ".".join(map(str, sys.version_info[:3]))
        payload = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        svg = plot_svg(sample, reference)
        args.out_dir.mkdir(parents=True, exist_ok=False)
        (args.out_dir / "yield.json").write_text(payload, encoding="utf-8")
        (args.out_dir / "emission.svg").write_text(svg, encoding="utf-8")
    except (KeyError, ValueError, TypeError, OSError, OverflowError) as exc:
        parser.exit(2, f"emission-yield: {exc}\n")


if __name__ == "__main__":
    main()
