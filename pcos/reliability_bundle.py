"""Export and verify the fixed first-fold reliability policy for fictional demos."""
import argparse
import hashlib
import json
from importlib.metadata import version
from itertools import product
from pathlib import Path
from sys import version_info

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from pcos.data import SYMPTOMS, load_data
from pcos.models import pipeline
from pcos.predict import load_report
from pcos.qsvc_study import row_hash
from pcos.reliability import calibrated, cutoff, outcome, partitions, score_model, select_threshold, sigmoid
from pcos.train import SEED

SCHEMA = "pcos-reliability-bundle-v1"
TARGET = .8
MODEL = "Full logistic"
VERSIONS = ("numpy", "pandas", "scikit-learn", "scipy", "joblib")


def runtime():
    return {"python": f"{version_info.major}.{version_info.minor}",
            **{name: version(name) for name in VERSIONS}}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def estimate(bundle, inputs):
    frame = pd.DataFrame([inputs], columns=bundle["features"])
    probability = float(calibrated(bundle["calibrator"], score_model(bundle["pipeline"], frame))[0])
    threshold = bundle["threshold"]
    if abs(probability - threshold) < bundle["margin"]:
        return "abstained"
    return "positive" if probability >= threshold else "negative"


def fictional_examples(bundle):
    # Designed demonstration profiles. Never read inputs from evaluated patients.
    starting = {"Age (yrs)": 26, "BMI": 24, "Cycle length(days)": None}
    found = {}
    varying = ("Cycle(R/I)", "Weight gain(Y/N)", "hair growth(Y/N)",
               "Skin darkening (Y/N)", "Pimples(Y/N)")
    for values in product((2, 4), *((0, 1),) * 4):
        inputs = starting | dict(zip(varying, values))
        state = estimate(bundle, inputs)
        kind = "abstention" if state == "abstained" else "classification"
        found.setdefault(kind, {"id": kind, "inputs": inputs, "verified_state": state})
        if len(found) == 2:
            return list(found.values())
    raise ValueError("The fixed fictional profiles did not produce both required outcomes.")


def export(workbook, study_dir, output, sheet):
    report = load_report(study_dir)
    if (report["schema"] != "pcos-reliability-v1" or report["smoke"] or report["records"] != 541
            or report["sheet"] != sheet or report["dataset_sha256"] != digest(workbook)):
        raise ValueError("Use the exact workbook and a complete verified reliability report.")
    X, y, _ = load_data(workbook, sheet)
    X = X[[name for name in X if name in SYMPTOMS]]
    splitter = StratifiedKFold(5, shuffle=True, random_state=SEED)
    train, test = next(splitter.split(X, y))
    fit, cal, policy = partitions(train, y, SEED + 1)
    fold = report["folds"][0]
    hashes = dict(zip(("fit", "calibration", "policy", "evaluation"),
                      map(row_hash, (fit, cal, policy, test))))
    if fold["fold"] != 1 or hashes != fold["row_hashes"]:
        raise ValueError("The reconstructed partitions do not match the study.")
    model = pipeline("Logistic Regression", "all", SEED).fit(X.iloc[fit], y.iloc[fit])
    link = sigmoid(score_model(model, X.iloc[cal]), y.iloc[cal])
    policy_scores = calibrated(link, score_model(model, X.iloc[policy]))
    threshold = float(select_threshold(policy_scores, y.iloc[policy]))
    margin = cutoff(policy_scores, threshold, TARGET)
    bundle = {"pipeline": model, "calibrator": link, "features": list(X),
              "threshold": threshold, "margin": margin}
    test_scores = calibrated(link, score_model(model, X.iloc[test]))
    check = outcome(y.iloc[test], test_scores >= threshold, test_scores,
                    np.abs(test_scores - threshold) >= margin)
    saved = fold["models"][MODEL]
    expected = next(row for row in saved["curve"] if row["target"] == TARGET)
    if (threshold != saved["threshold"] or not np.isclose(margin, expected["margin"], atol=1e-10, rtol=0)
            or not all(np.allclose(value, expected[key], atol=1e-10, rtol=0)
                       for key, value in check.items())):
        raise ValueError("The fitted policy did not reproduce the saved first-fold evaluation.")
    examples = fictional_examples(bundle)
    output.mkdir(parents=True, exist_ok=False)
    joblib.dump(bundle, output / "model.joblib")
    manifest = {
        "schema": SCHEMA, "model": MODEL, "fold": 1, "target_coverage": TARGET,
        "dataset_sha256": report["dataset_sha256"], "report_sha256": digest(study_dir / "report.json"),
        "bundle_sha256": digest(output / "model.joblib"), "runtime": runtime(),
        "row_hashes": hashes, "threshold": threshold, "margin": margin, "examples": examples,
    }
    pending = output / "manifest.json.tmp"
    pending.write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    pending.replace(output / "manifest.json")


def load_verified(directory, study_dir):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    artifact = directory / "model.joblib"
    if (manifest["schema"] != SCHEMA or manifest["runtime"] != runtime()
            or manifest["report_sha256"] != digest(study_dir / "report.json")
            or manifest["bundle_sha256"] != digest(artifact)):
        raise ValueError("Bundle, report or installed versions differ from the verified export.")
    # This is an operator-controlled trusted directory. Hashes check compatibility,
    # not authenticity of arbitrary Joblib files.
    bundle = joblib.load(artifact)
    if any(bundle[key] != manifest[key] for key in ("threshold", "margin")):
        raise ValueError("Policy settings do not match the verified manifest.")
    examples = manifest["examples"]
    actual = [estimate(bundle, item["inputs"]) for item in examples]
    if (len(examples) != 2 or {item["id"] for item in examples} != {"classification", "abstention"}
            or actual.count("abstained") != 1
            or any(state != item["verified_state"] or ((state == "abstained") != (item["id"] == "abstention"))
                   for state, item in zip(actual, examples))):
        raise ValueError("Fictional example outcomes failed verification.")
    return manifest, bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--study", type=Path, default=Path("runs/pcos_reliability_study"))
    parser.add_argument("--output", type=Path, default=Path("runs/pcos_reliability_demo"))
    parser.add_argument("--sheet", default="Full_new")
    args = parser.parse_args()
    export(args.data, args.study, args.output, args.sheet)


if __name__ == "__main__":
    main()
