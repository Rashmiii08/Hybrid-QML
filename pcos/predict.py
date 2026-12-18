"""Local inference using the feature contract stored with each trained model."""
import json
from pathlib import Path

from pcos.validation import validate_inputs


def load_report(run_dir):
    return json.loads((Path(run_dir) / "report.json").read_text(encoding="utf-8"))


def load_model(run_dir, artifact):
    if Path(artifact).name != artifact or not artifact.endswith(".joblib"):
        raise ValueError("Invalid model artifact name.")
    import joblib

    return joblib.load(Path(run_dir) / artifact)


class InputRejected(ValueError):
    def __init__(self, validation):
        self.validation = validation
        super().__init__(next(item.message for item in validation.issues if item.blocking))


def input_frame(features, inputs):
    """Prepare one ordered row, with omissions represented for the fitted imputers."""
    import numpy as np
    import pandas as pd

    row = [np.nan if inputs.get(name) is None else float(inputs[name]) for name in features]
    return pd.DataFrame([row], columns=features)


def predict_checked(bundle, inputs):
    """Apply the same gate for all callers and return the exact checks used."""
    validation = validate_inputs(bundle, inputs)
    if not validation.can_predict:
        raise InputRejected(validation)

    label = bundle["pipeline"].predict(input_frame(bundle["features"], inputs))[0]
    return int(label), validation


def predict(bundle, inputs):
    """Preserve the original integer-returning Python entry point."""
    return predict_checked(bundle, inputs)[0]
