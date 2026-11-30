"""Local inference using the feature contract stored with each trained model."""
import json
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from pcos.data import CATEGORY_VALUES


def load_report(run_dir):
    return json.loads((Path(run_dir) / "report.json").read_text(encoding="utf-8"))


def load_model(run_dir, artifact):
    if Path(artifact).name != artifact or not artifact.endswith(".joblib"):
        raise ValueError("Invalid model artifact name.")
    return joblib.load(Path(run_dir) / artifact)


def predict(bundle, inputs):
    features = bundle["features"]
    if set(inputs) != set(features):
        raise ValueError("Fill the fields for the selected model.")
    if all(value is None for value in inputs.values()):
        raise ValueError("Enter at least one observed value.")
    normalized = {}
    for name in features:
        value = inputs[name]
        if value is None:
            normalized[name] = np.nan
            continue
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"{name} requires a finite value.")
        if name in CATEGORY_VALUES and number not in CATEGORY_VALUES[name]:
            raise ValueError(f"{name} has an unsupported code.")
        normalized[name] = number
    return int(bundle["pipeline"].predict(pd.DataFrame([normalized], columns=features))[0])
