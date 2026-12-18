"""Exact per-input contributions to a saved binary logistic decision score."""

from pydantic import BaseModel, FiniteFloat

from pcos.input_fields import LABELS
from pcos.predict import input_frame


class FeatureContribution(BaseModel):
    feature: str
    label: str
    contribution: FiniteFloat


class LocalExplanation(BaseModel):
    """Scores and contributions in uncalibrated log-odds for class 1."""

    reference_score: FiniteFloat
    raw_score: FiniteFloat
    contributions: list[FeatureContribution]


def encoded_fields(preprocessor):
    """Map fitted numeric and one-hot columns back to their original inputs."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    if not isinstance(preprocessor, ColumnTransformer):
        return None
    names = []
    for group, fitted, fields in preprocessor.transformers_:
        if not len(fields):
            continue
        if not isinstance(fitted, Pipeline) or len(fitted.steps) != 2:
            return None
        (_, imputer), (_, transform) = fitted.steps
        if not isinstance(imputer, SimpleImputer) or imputer.add_indicator:
            return None
        if group == "numeric" and imputer.strategy == "median" and isinstance(transform, StandardScaler):
            encoded = list(fields)
        elif (group == "categorical" and imputer.strategy == "most_frequent"
              and isinstance(transform, OneHotEncoder) and transform.drop is None
              and transform.min_frequency is None and transform.max_categories is None):
            encoded = [
                field for field, categories in zip(fields, transform.categories_, strict=True)
                for _ in categories
            ]
        else:
            return None
        if preprocessor.output_indices_[group] != slice(len(names), len(names) + len(encoded)):
            return None
        names.extend(encoded)
    return names


def explain_logistic(bundle, inputs) -> LocalExplanation | None:
    """Apply the fitted pipeline to the example and a fully imputed reference."""
    import numpy as np
    from scipy.sparse import issparse
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    from pcos.models import ClinicalSelector

    fitted = bundle.get("pipeline")
    if not isinstance(fitted, Pipeline) or tuple(fitted.named_steps) != ("select", "prepare", "model"):
        return None
    selector, preprocessor, classifier = (step for _, step in fitted.steps)
    if not isinstance(selector, ClinicalSelector) or not isinstance(classifier, LogisticRegression):
        return None
    try:
        if classifier.classes_.tolist() != [0, 1]:
            return None
        fields = encoded_fields(preprocessor)
        if not fields or not set(fields).issubset(bundle["features"]):
            return None

        # The extra blank row is a mathematical reference for the fitted imputers.
        pair = input_frame(bundle["features"], inputs).reindex([0, 1])
        transformed = fitted[:-1].transform(pair)
        raw_score, reference_score = classifier.decision_function(transformed)
        dense = transformed.toarray() if issparse(transformed) else transformed
        if dense.shape != (2, len(fields)) or classifier.coef_.shape != (1, len(fields)):
            return None
        differences = (dense[0] - dense[1]) * classifier.coef_[0]
        if not np.isclose(reference_score + differences.sum(), raw_score, atol=1e-10, rtol=1e-10):
            return None

        totals = dict.fromkeys(fields, 0.0)
        for name, value in zip(fields, differences, strict=True):
            totals[name] += float(value)
        contributions = [
            FeatureContribution(feature=name, label=LABELS.get(name, name), contribution=value)
            for name, value in sorted(totals.items(), key=lambda item: (-abs(item[1]), item[0]))
        ]
        return LocalExplanation(reference_score=reference_score, raw_score=raw_score, contributions=contributions)
    except (ArithmeticError, AttributeError, IndexError, KeyError, TypeError, ValueError):
        # Incompatible metadata or preprocessing can leave a valid prediction unexplained.
        return None
