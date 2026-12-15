"""Software safety checks on fictional schemas. These are not clinical validation data."""
import json
import math
from unittest.mock import Mock

import pytest

from pcos.data import CATEGORY_VALUES, CLINICAL
from pcos.input_fields import BLOOD_GROUPS, GUIDANCE, LABELS, UNITS
from pcos.predict import predict
from pcos.validation import VERSION, validate_inputs


AGE = "Age (yrs)"
PULSE = "Pulse rate(bpm)"
WEIGHT = "Weight (Kg)"
HEIGHT = "Height(Cm)"
SYSTOLIC = "BP _Systolic (mmHg)"
DIASTOLIC = "BP _Diastolic (mmHg)"
FSH = "FSH(mIU/mL)"
LH = "LH(mIU/mL)"
HIP = "Hip(inch)"
WAIST = "Waist(inch)"
RATIO = "Waist:Hip Ratio"
CLASSICAL = "/api/models/classical.joblib"
QUANTUM = "/api/models/qsvc.joblib"


def bundle(bounds):
    # No fitting or artifact access. The mock records exactly what reaches inference.
    pipeline = Mock()
    pipeline.predict.return_value = [1]
    return {"features": list(bounds), "observed_range": bounds, "pipeline": pipeline}


def test_field_catalog_covers_the_legacy_model_keys():
    assert len(CLINICAL) == 36
    assert set(CLINICAL) == set(LABELS) == set(UNITS) == set(GUIDANCE)
    assert {key for key, unit in UNITS.items() if not unit} == set(CATEGORY_VALUES)
    assert tuple(BLOOD_GROUPS) == CATEGORY_VALUES["Blood Group"]
    assert UNITS["RBS(mg/dl)"] == "mg/dL" and "Random" in LABELS["RBS(mg/dl)"]


@pytest.mark.parametrize("pulse, unusual, outside", [
    (45, True, False), (60, False, False), (100, False, True),
])
def test_adult_resting_pulse_guidance_is_separate_from_training_support(pulse, unusual, outside):
    saved = bundle({AGE: [18, 48], PULSE: [13, 82]})
    result = validate_inputs(saved, {AGE: 26, PULSE: pulse})
    warnings = [issue for issue in result.issues if issue.kind == "unusual"]
    limits = [issue for issue in result.issues if issue.kind == "outside"]
    assert bool(warnings) == unusual
    assert bool(limits) == outside
    assert result.can_predict == (not outside)
    for warning in warnings:
        assert PULSE in warning.fields and warning.reference and not warning.blocking
        assert "fatal" not in warning.message.casefold()
    for limit in limits:
        assert PULSE in limit.fields and limit.blocking and limit.message

    # The same 100 bpm value can be supported by a different software fixture.
    wider = bundle({AGE: [18, 48], PULSE: [13, 120]})
    assert validate_inputs(wider, {AGE: 26, PULSE: pulse}).can_predict


@pytest.mark.parametrize("field", [
    AGE, WEIGHT, HEIGHT, "BMI", HIP, WAIST, RATIO, PULSE, "RR (breaths/min)",
    SYSTOLIC, DIASTOLIC, "Hb(g/dl)", "RBS(mg/dl)",
])
def test_recorded_zero_cannot_override_positive_measurement_requirement(field):
    saved = bundle({field: [0, 200]})
    result = validate_inputs(saved, {field: 0})
    assert not result.can_predict
    assert any(i.kind == "invalid" and i.blocking and field in i.fields for i in result.issues)


def test_a_recorded_zero_count_is_distinct_from_missing_information():
    values = {"Follicle No. (L)": 0, "Follicle No. (R)": None}
    result = validate_inputs(bundle({name: [0, 20] for name in values}), values)
    assert result.can_predict
    missing = {name for i in result.issues if i.kind == "missing" for name in i.fields}
    assert missing == {"Follicle No. (R)"}


@pytest.mark.parametrize("field,value", [
    (WEIGHT, -1), (HEIGHT, -1), (HEIGHT, math.inf), (HEIGHT, -math.inf),
    (HEIGHT, math.nan), (WEIGHT, 1e308), ("Follicle No. (R)", 1.5),
    ("Follicle No. (L)", -1), ("AMH(ng/mL)", -1), ("Cycle(R/I)", 5),
    ("Blood Group", 19), ("hair growth(Y/N)", 2),
])
def test_direct_prediction_cannot_bypass_validation(field, value):
    saved = bundle({field: [0, 200]})
    assert not validate_inputs(saved, {field: value}).can_predict
    with pytest.raises(ValueError):
        predict(saved, {field: value})
    saved["pipeline"].predict.assert_not_called()


@pytest.mark.parametrize("consistent, changed_field, conflicting", [
    ({WEIGHT: 64, HEIGHT: 162, "BMI": 24.4}, "BMI", 38),
    ({SYSTOLIC: 120, DIASTOLIC: 80}, DIASTOLIC, 120),
    ({SYSTOLIC: 120, DIASTOLIC: 80}, DIASTOLIC, 130),
    ({HIP: 40, WAIST: 32, RATIO: .8}, RATIO, 1.5),
    ({FSH: 6, LH: 3, "FSH/LH": 2}, "FSH/LH", 5),
])
def test_conflicts_are_checked_only_with_complete_measurements(consistent, changed_field, conflicting):
    saved = bundle({field: [0, 200] for field in consistent})
    assert validate_inputs(saved, consistent).can_predict
    result = validate_inputs(saved, {**consistent, changed_field: conflicting})
    assert not result.can_predict
    assert any(i.kind == "conflict" and i.blocking and set(i.fields) == set(consistent) for i in result.issues)
    incomplete = validate_inputs(saved, {**consistent, changed_field: None})
    assert incomplete.can_predict
    assert any(i.kind == "missing" and changed_field in i.fields for i in incomplete.issues)
    assert not any(i.kind == "conflict" for i in incomplete.issues)


def test_zero_lh_cannot_support_a_supplied_fsh_lh_ratio():
    saved = bundle({FSH: [0, 12], LH: [0, 20], "FSH/LH": [0, 5]})
    result = validate_inputs(saved, {FSH: 6, LH: 0, "FSH/LH": 2})
    assert not result.can_predict
    assert any(i.blocking and "FSH/LH" in i.fields for i in result.issues)


def test_ratio_check_allows_rounding_and_also_checks_unsupported_values():
    saved = bundle({HIP: [26, 48], WAIST: [24, 47], RATIO: [0.76, 0.98]})
    assert validate_inputs(saved, {HIP: 40, WAIST: 33, RATIO: 0.83}).can_predict
    result = validate_inputs(saved, {HIP: 40, WAIST: 33, RATIO: 1.1})
    assert {i.kind for i in result.issues} == {"outside", "conflict"}
    assert not result.can_predict


def test_extreme_finite_inputs_cannot_break_the_arithmetic_check():
    saved = bundle({HEIGHT: [137, 180], WEIGHT: [31, 108], "BMI": [12, 39]})
    result = validate_inputs(saved, {HEIGHT: 1e-305, WEIGHT: 1e307, "BMI": 30})
    assert sum(i.code == "outside_training" for i in result.issues) == 2
    assert any(i.code == "bmi_mismatch" and i.blocking for i in result.issues)
    assert not result.can_predict


def test_missing_bounds_stop_inference_for_a_supplied_value():
    saved = bundle({AGE: [20, 48], PULSE: None})
    result = validate_inputs(saved, {AGE: 26, PULSE: 60})
    assert {(i.kind, i.code) for i in result.issues} == {("unsupported", "no_bounds")}
    with pytest.raises(ValueError, match="no usable training bounds"):
        predict(saved, {AGE: 26, PULSE: 60})
    saved["pipeline"].predict.assert_not_called()
    assert validate_inputs(saved, {AGE: 26, PULSE: None}).can_predict


def test_adult_resting_reference_is_conditional_on_age():
    saved = bundle({AGE: [12, 48], PULSE: [13, 82]})
    pediatric = validate_inputs(saved, {AGE: 16, PULSE: 45})
    assert pediatric.can_predict
    assert {i.code for i in pediatric.issues} == {"age_context"}
    missing_age = validate_inputs(saved, {AGE: None, PULSE: 45})
    assert missing_age.can_predict
    assert any(i.code == "resting_pulse" and "For an adult at rest" in i.message for i in missing_age.issues)


@pytest.mark.parametrize("field,value", [
    ("AMH(ng/mL)", 3), ("TSH (mIU/L)", 2), ("Cycle length(days)", 0),
])
def test_context_is_disclosed_without_inventing_numeric_cutoffs(field, value):
    saved = bundle({field: [0, 10]})
    result = validate_inputs(saved, {field: value})
    assert result.can_predict
    assert any(i.kind == "context" and field in i.fields and not i.blocking for i in result.issues)
    assert not any(i.kind == "unusual" for i in result.issues)


@pytest.fixture
def api_models(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from pcos import api

    saved = {
        "classical.joblib": bundle({AGE: [18, 48], PULSE: [13, 82], WEIGHT: [36, 103]}),
        "qsvc.joblib": bundle({"hair growth(Y/N)": [0, 1], "Cycle(R/I)": [2, 4]}),
    }
    rows = {
        model_id: {"artifact": model_id, "features": saved[model_id]["features"],
                   "model": name, "scenario": scenario}
        for model_id, name, scenario in [
            ("classical.joblib", "Logistic Regression", "clinical"),
            ("qsvc.joblib", "QSVC", "symptoms"),
        ]
    }
    monkeypatch.setattr(api, "model_index", lambda: rows)
    monkeypatch.setattr(api, "bundle", saved.__getitem__)
    with TestClient(api.app) as client:
        yield client, saved["classical.joblib"]["pipeline"], saved["qsvc.joblib"]["pipeline"]


def test_validation_and_result_match_without_clipping_or_replacing_values(api_models):
    client, classical, quantum = api_models
    payload = {"inputs": {PULSE: 45, WEIGHT: None, AGE: 26}}
    preview = client.post(CLASSICAL + "/validate", json=payload)
    assert preview.status_code == 200
    classical.predict.assert_not_called()
    report = preview.json()
    assert report["can_predict"] and report["version"] == VERSION
    assert {"missing", "unusual"} <= {i["kind"] for i in report["issues"]}
    assert all({"fields", "code", "message", "blocking", "reference"} <= i.keys() for i in report["issues"])
    result = client.post(CLASSICAL + "/predict", json=payload)
    assert result.status_code == 200
    body = result.json()
    assert body["validation"] == report
    assert body["imputed_fields"] == [WEIGHT]
    assert body["outside_observed_range"] == []
    assert body["experimental_class"] == "PCOS-positive class"
    classical.predict.assert_called_once()
    frame = classical.predict.call_args.args[0]
    assert list(frame.columns) == [AGE, PULSE, WEIGHT]
    assert frame.iloc[0][PULSE] == 45 and math.isnan(frame.iloc[0][WEIGHT])
    quantum.predict.assert_not_called()


@pytest.mark.parametrize("inputs", [
    {AGE: 26, PULSE: 100, WEIGHT: None},
    {AGE: None, PULSE: None, WEIGHT: None},
    {AGE: 26, PULSE: None, WEIGHT: -12345.6789},
    {AGE: 26, PULSE: 60},
    {AGE: 26, PULSE: 60, WEIGHT: None, "unexpected-private-field": 1},
])
def test_blocked_prediction_returns_same_issues_as_preview_without_echoing_input(api_models, inputs):
    client, classical, _ = api_models
    payload = {"inputs": inputs}
    preview = client.post(CLASSICAL + "/validate", json=payload)
    assert preview.status_code == 200
    result = client.post(CLASSICAL + "/predict", json=payload)
    assert result.status_code == 422
    assert isinstance(result.json()["detail"], str)
    assert "experimental_class" not in result.json()
    report = result.json()["validation"]
    assert report == preview.json() and not report["can_predict"]
    assert any(i["blocking"] for i in report["issues"])
    assert "12345.6789" not in result.text and "unexpected-private-field" not in result.text
    classical.predict.assert_not_called()


@pytest.mark.parametrize("value", [math.inf, -math.inf, math.nan, True, "do-not-echo-this"])
def test_malformed_measurements_do_not_reach_inference(api_models, value):
    client, classical, _ = api_models
    # Explicit serialization exercises invalid JSON numbers rejected by HTTPX's json= encoder.
    raw = json.dumps({"inputs": {AGE: 26, PULSE: value, WEIGHT: None}})
    for action in ("/validate", "/predict"):
        result = client.post(CLASSICAL + action, content=raw, headers={"Content-Type": "application/json"})
        assert result.status_code == 422
        assert "do-not-echo-this" not in result.text
        assert not result.json()["validation"]["can_predict"]
        assert any(i["blocking"] for i in result.json()["validation"]["issues"])
    classical.predict.assert_not_called()


def test_selected_model_schema_controls_fields_and_category_codes(api_models):
    client, classical, quantum = api_models
    valid = {"inputs": {"hair growth(Y/N)": 0, "Cycle(R/I)": 4}}
    wrong_code = {"inputs": {"hair growth(Y/N)": 0, "Cycle(R/I)": 3}}
    assert client.post(CLASSICAL + "/predict", json=valid).status_code == 422
    assert client.post(QUANTUM + "/predict", json=wrong_code).status_code == 422
    quantum.predict.assert_not_called()
    assert client.post(QUANTUM + "/predict", json=valid).status_code == 200
    quantum.predict.assert_called_once()
    classical.predict.assert_not_called()
