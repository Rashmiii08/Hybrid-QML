"""Qureva accounts, fictional demonstrations and trusted PCOS experiments."""

from hashlib import file_digest
from functools import lru_cache
from pathlib import Path
from threading import Lock
import time
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from pcos.auth import router as auth_router
from pcos.data import CATEGORY_VALUES
from pcos.history import (
    BenchmarkSnapshot, ReliabilitySnapshot, SavedInput, authorize_run, issue_receipt, router as history_router,
)
from pcos.input_fields import BLOOD_GROUPS, GUIDANCE, LABELS, UNITS
from pcos.local_explanation import LocalExplanation, explain_logistic
from pcos.predict import InputRejected, load_model, load_report, predict_checked
from pcos.runtime import RELIABILITY_BUNDLE, RUNS, cache_limit, run_directory
from pcos.validation import (
    Validation, invalid_value, issue, report as validation_report, training_bounds, validate_inputs,
)

app = FastAPI(title="Qureva AI", version="1.0.0")
app.include_router(auth_router)
DEMO = {
    "Age (yrs)": 26., "Weight (Kg)": 64., "Height(Cm)": 162., "BMI": 24.4,
    "Cycle(R/I)": 4, "Weight gain(Y/N)": 0, "hair growth(Y/N)": 1,
    "Skin darkening (Y/N)": 0, "Hair loss(Y/N)": 0, "Pimples(Y/N)": 1,
    "Fast food (Y/N)": 0, "Reg.Exercise(Y/N)": 1,
}
NUMBERS = ("accuracy", "balanced_accuracy", "sensitivity", "specificity", "precision", "f1", "roc_auc")


class ModelSummary(BaseModel):
    id: str
    model: str
    scenario: str
    cohort: str
    features: list[str]
    available: bool
    metrics: dict[str, float]
    train_count: int
    test_count: int
    train_seconds: float
    inference_seconds: float
    qubits: int | None
    confusion_matrix: list[list[int]]


class Feature(BaseModel):
    name: str
    label: str
    unit: str
    guidance: str
    kind: Literal["category", "number"]
    choices: dict[int, str]
    observed_range: tuple[float, float] | None
    example: float | None


class PredictionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    inputs: dict[str, Annotated[FiniteFloat, Field(strict=True)] | None] = Field(max_length=50)


class AssessmentRunInput(PredictionInput):
    explain: bool = Field(default=False, strict=True)


class PredictionOutput(BaseModel):
    experimental_class: Literal["PCOS-positive class", "PCOS-negative class"]
    imputed_fields: list[str]
    outside_observed_range: list[str]
    validation: Validation
    local_explanation: LocalExplanation | None = None


class SavablePrediction(PredictionOutput):
    receipt: str


class ValidationFailure(BaseModel):
    detail: str
    validation: Validation


def rejected(validation: Validation):
    detail = next(item.message for item in validation.issues if item.blocking)
    body = ValidationFailure(detail=detail, validation=validation)
    return JSONResponse(body.model_dump(mode="json"), status_code=422, headers={"Cache-Control": "no-store"})


def directory(name):
    env, default, _ = RUNS[name]
    return run_directory(env, default)


@lru_cache(maxsize=cache_limit("QUREVA_REPORT_CACHE_SIZE", 12))
def cached_report(root, stamp):
    return load_report(root)


def report(name):
    root = directory(name)
    try:
        data = cached_report(root, (root / "report.json").stat().st_mtime_ns)
    except FileNotFoundError:
        raise HTTPException(404, f"Saved {name} report is missing. Restore {root.name}/report.json.")
    except (OSError, ValueError):
        raise HTTPException(503, f"Saved {name} report could not be opened.")
    schema = RUNS[name][2]
    if not isinstance(data, dict) or (schema and data.get("schema") != schema):
        raise HTTPException(503, f"Saved {name} report has an incompatible format.")
    required = {
        "benchmark": ("data", "results"), "repeated": ("folds",),
        "reliability": ("summary", "folds"), "classical": ("summary", "audit", "outer_folds"),
    }.get(name, ("results",))
    if any(key not in data for key in required):
        raise HTTPException(503, f"Saved {name} report is incomplete.")
    return data


def study_report(name):
    data = report(name)
    try:
        workbook = report("benchmark").get("dataset_sha256")
    except HTTPException:
        workbook = None
    if workbook and data.get("dataset_sha256") != workbook:
        raise HTTPException(409, f"The saved {name} report uses a different workbook from the benchmark.")
    return data


def model_index():
    return {row["artifact"]: row for row in report("benchmark")["results"]}


def model_row(model_id):
    row = model_index().get(model_id)
    if row is None:
        raise HTTPException(404, "That model is not in the saved benchmark report.")
    return row


def model_path(model_id):
    root = directory("benchmark")
    path = root / model_id
    if path.parent != root or path.resolve().parent != root or not model_id.endswith(".joblib"):
        raise HTTPException(404, "Invalid saved model identifier.")
    return path


@lru_cache(maxsize=cache_limit("QUREVA_MODEL_CACHE_SIZE", 16))
def cached_model(root, name, stamp):
    return load_model(root, name)


def bundle(model_id):
    path = model_path(model_id)
    try:
        return cached_model(path.parent, path.name, path.stat().st_mtime_ns)
    except FileNotFoundError:
        raise HTTPException(404, "Saved model file missing. Restore the original run directory.")
    except Exception:
        raise HTTPException(503, "Saved model could not be opened. Check the trusted artifact and pinned Python dependencies.")


def metrics_of(row):
    return {key: row["metrics"][key] for key in NUMBERS if key in row["metrics"]}


def summary(row):
    return ModelSummary(
        id=row["artifact"], model=row["model"], scenario=row["scenario"], cohort=row["cohort"],
        features=row["features"], available=model_path(row["artifact"]).is_file(),
        metrics=metrics_of(row), qubits=(row["quantum"] or {}).get("qubits"),
        train_count=row["train_count"], test_count=row["test_count"],
        train_seconds=row["train_seconds"], inference_seconds=row["inference_seconds"],
        confusion_matrix=row["metrics"]["confusion_matrix"],
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    if request.scope.get("endpoint") in (validate_assessment, prediction):
        # Do not expose submitted values, arbitrary keys or Pydantic diagnostics.
        fields = [err["loc"][2] for err in exc.errors()
                  if len(err["loc"]) >= 3 and err["loc"][1] == "inputs" and err["loc"][2] in LABELS]
        return rejected(validation_report([issue(
            "invalid", "payload", fields, "Send only the selected model’s fields as finite numbers or null."
        )]))
    return JSONResponse({"detail": "Send numeric values or null for the selected model’s fields."}, status_code=422)


@app.get("/healthz", include_in_schema=False)
async def liveness():
    return {"status": "ok"}


@app.get("/api/health")
def health():
    states = {}
    for name in RUNS:
        if name == "classical":
            continue
        try:
            report(name)
            states[name] = "available"
        except HTTPException as exc:
            states[name] = "missing" if exc.status_code == 404 else "unreadable"
    return {"status": "ok", "reports": states}


@app.get("/api/dataset")
def dataset():
    data = report("benchmark")["data"]
    return {
        "records": data["records"], "classes": data["classes"], "sheet": data["sheet"],
        "columns": len(data["missing"]), "missing": data["missing"],
        "duplicates": data["duplicate_records"], "outliers": data["outliers"],
        "correlations": data["correlation"],
    }


@app.get("/api/models", response_model=list[ModelSummary])
def models():
    return [summary(row) for row in model_index().values()]


@app.get("/api/models/{model_id}", response_model=ModelSummary)
def performance(model_id: str):
    return summary(model_row(model_id))


def category_labels(name: str) -> dict[int, str]:
    if "(Y/N)" in name:
        return {0: "No", 1: "Yes"}
    if name == "Cycle(R/I)":
        return {2: "Regular", 4: "Irregular"}
    if name == "Blood Group":
        return {value: f"{label} ({value})" for value, label in BLOOD_GROUPS.items()}
    return {value: str(value) for value in CATEGORY_VALUES.get(name, ())}


@app.get("/api/models/{model_id}/features", response_model=list[Feature])
def features(model_id: str):
    row = model_row(model_id)
    saved = bundle(model_id)
    return [
        Feature(
            unit=UNITS[name], guidance=GUIDANCE[name], name=name, label=LABELS[name],
            kind="category" if name in CATEGORY_VALUES else "number", choices=category_labels(name),
            observed_range=training_bounds(saved, name),
            example=DEMO.get(name) if row["scenario"] == "symptoms" else None,
        )
        for name in saved["features"]
    ]


def snapshot_inputs(names, inputs) -> list[SavedInput]:
    return [
        SavedInput(
            name=name, label=LABELS[name], unit=UNITS[name], value=inputs.get(name),
            choice=category_labels(name).get(inputs.get(name)),
        )
        for name in names
    ]


# A saved QSVC kernel owns mutable caches. Serialize local inference calls.
prediction_lock = Lock()


@app.post("/api/models/{model_id}/validate", response_model=Validation,
          responses={422: {"model": ValidationFailure}})
def validate_assessment(model_id: str, request: PredictionInput, response: Response):
    """Inspect a fictional draft without calling the model or persisting the inputs."""
    model_row(model_id)
    response.headers["Cache-Control"] = "no-store"
    return validate_inputs(bundle(model_id), request.inputs)


def checked_prediction(saved, inputs, *, explain: bool = False) -> PredictionOutput:
    try:
        with prediction_lock:
            label, validation = predict_checked(saved, inputs)
    except InputRejected:
        raise
    except Exception as exc:
        raise HTTPException(503, "Prediction could not complete with this saved model.") from exc
    output = PredictionOutput(
        experimental_class="PCOS-positive class" if label else "PCOS-negative class",
        imputed_fields=[key for key, value in inputs.items() if value is None],
        outside_observed_range=[],  # Out-of-support inputs now return 422 before inference.
        validation=validation,
    )
    if explain:
        output.local_explanation = explain_logistic(saved, inputs)
    return output


@app.post("/api/models/{model_id}/predict", response_model=PredictionOutput,
          response_model_exclude_unset=True, responses={422: {"model": ValidationFailure}})
def prediction(model_id: str, request: AssessmentRunInput, response: Response):
    model_row(model_id)
    saved = bundle(model_id)
    response.headers["Cache-Control"] = "no-store"
    try:
        return checked_prediction(saved, request.inputs, explain=request.explain)
    except InputRejected as exc:
        return rejected(exc.validation)


def file_stamp(path: Path) -> tuple[int, int, int]:
    status = path.stat()
    return status.st_mtime_ns, status.st_size, status.st_ino


@lru_cache(maxsize=64)
def recorded_sha256(path: Path, stamp: tuple[int, int, int]) -> str:
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


@history_router.post("/run/benchmark/{model_id}", response_model=SavablePrediction,
                     response_model_exclude_unset=True)
def run_benchmark_for_history(model_id: str, data: AssessmentRunInput, request: Request):
    owner_id, token = authorize_run(request)
    paths = (model_path(model_id), directory("benchmark") / "report.json")
    try:
        stamps = [file_stamp(path) for path in paths]
    except FileNotFoundError as exc:
        raise HTTPException(404, "Restore the saved model and its benchmark report.") from exc
    row = model_row(model_id)
    saved = bundle(model_id)
    try:
        output = checked_prediction(saved, data.inputs, explain=data.explain)
    except InputRejected as exc:
        return rejected(exc.validation)
    artifact_sha, report_sha = (recorded_sha256(path, stamp) for path, stamp in zip(paths, stamps))
    if stamps != [file_stamp(path) for path in paths]:
        raise HTTPException(409, "The saved model or report changed during this run. Please try again.")
    snapshot = BenchmarkSnapshot(
        evaluated_at=int(time.time()), model_id=model_id, model_name=row["model"], scenario=row["scenario"],
        artifact_sha256=artifact_sha, report_sha256=report_sha,
        classification=output.experimental_class, inputs=snapshot_inputs(saved["features"], data.inputs),
        validation=output.validation, cohort=row["cohort"], train_count=row["train_count"],
        test_count=row["test_count"], qubits=(row["quantum"] or {}).get("qubits"), metrics=metrics_of(row),
    )
    return SavablePrediction(**output.model_dump(exclude_unset=True), receipt=issue_receipt(owner_id, token, snapshot))


@app.get("/api/models/{model_id}/explainability")
def explainability(model_id: str):
    return {"scope": "global", "importance": [
        {"feature": LABELS.get(row["feature"], row["feature"]), "mean": row["mean"], "std": row["std"]}
        for row in model_row(model_id)["importance"]
    ]}


@app.get("/api/comparisons")
def comparisons():
    study = study_report("learning")
    return [
        {key: row[key] for key in ("budget", "train_count", "test_count", "features", "selector")}
        | {"models": [
            {"name": m["model"], "metrics": metrics_of(m), "fit_seconds": m["train_seconds"],
             "prediction_seconds": m["inference_seconds"], "circuit": m["circuit"]}
            for m in row["models"]
        ]}
        for row in study["results"]
    ]


def research_result(row):
    return {key: row[key] for key in (
        "method", "model", "budget", "qubits", "features", "circuit", "kernel_seconds",
        "train_seconds", "inference_seconds",
    )} | {"metrics": metrics_of(row)}


@app.get("/api/research/classical")
def classical_optimization():
    """Expose study-level summaries without fold hashes, artifacts or individual data."""
    data = study_report("classical")
    try:
        return {
            "records": data["audit"]["records"], "outer_folds": data["outer_folds"],
            "exploratory": True, "scenarios": {
                name: {
                    "models": {
                        family: {key: item[key] for key in (
                            "mean", "sd", "confusion_matrix", "mean_train_seconds",
                            "mean_prediction_seconds",
                        )} for family, item in data["summary"][name]["models"].items()
                    },
                    "permutation_importance": data["summary"][name]["permutation_importance"],
                } for name in ("symptoms", "diagnostic_assisted")
            },
        }
    except (KeyError, TypeError):
        raise HTTPException(503, "The saved classical optimization report is incomplete.")


@app.get("/api/research/{study}")
def research(study: Literal["qamo", "repeated"]):
    data = study_report(study)
    if study == "repeated":
        if data.get("smoke") or data.get("records") != 541 or len(data["folds"]) != 5 or any(
            len(fold.get("results", [])) != 5 for fold in data["folds"]
        ):
            raise HTTPException(503, "The repeated validation report must contain the full five-fold study.")
        return {"records": data["records"], "folds": [
            {"fold": fold["fold"], "difference": fold["paired_balanced_accuracy_difference"],
             "original_seconds": fold["original_search"]["search_seconds"],
             "repeated_seconds": fold["repeated_search"]["search_seconds"],
             "results": [research_result(row) for row in fold["results"]]}
            for fold in data["folds"]
        ]}
    return {
        "records": data["records"],
        "results": [research_result(row) | {"fold": row["fold"]} for row in data["results"]],
        "frontiers": [{"fold": fold["fold"], "candidates": [
            {key: row[key] for key in ("budget", "recipe", "stability", "work", "balanced_accuracy", "sensitivity")}
            for row in fold["frontier"]
        ]} for fold in data["folds"]],
    }


def describe_circuit(circuit):
    return {
        "qubits": circuit.num_qubits, "depth": circuit.depth(),
        "gates": [{"name": instruction.operation.name,
                   "wires": [circuit.find_bit(q).index for q in instruction.qubits],
                   "parameters": [str(p) for p in instruction.operation.params]}
                  for instruction in circuit.data],
    }


@app.get("/api/models/{model_id}/circuit")
def saved_circuit(model_id: str):
    row = model_row(model_id)
    if not row["quantum"]:
        raise HTTPException(404, "This model does not use a quantum feature map.")
    kernel = bundle(model_id)["pipeline"].named_steps["model"].quantum_kernel
    return describe_circuit(kernel.feature_map) | {"features": row["features"], "configuration": row["quantum"]}


@app.get("/api/circuits/study/{budget}")
def study_circuit(budget: Literal["2", "3", "4"]):
    row = next((row for row in study_report("qamo")["results"]
                if row["model"] == "QSVC" and row["budget"] == int(budget)), None)
    if row is None:
        raise HTTPException(404, "No saved QAMO-FS configuration for that budget.")
    from pcos.models import fidelity_kernel

    config = row["circuit"]
    circuit = fidelity_kernel(row["budget"], **config).feature_map
    return describe_circuit(circuit) | {"features": row["features"], "configuration": config}


def reliability_study():
    data = study_report("reliability")
    if data.get("smoke") or data.get("records") != 541 or len(data["folds"]) != 5:
        raise HTTPException(503, "The full five-fold reliability report is required.")
    return data


@app.get("/api/reliability/research")
def reliability_research():
    data = reliability_study()
    curves = {}
    for name, key in (("Native full logistic", "native_bins"), ("Calibrated full logistic", "calibrated_bins")):
        entries = []
        for group in zip(*(fold["models"]["Full logistic"][key] for fold in data["folds"])):
            count = sum(row["count"] for row in group)
            if count:
                entries.append({
                    "probability": sum(row["probability_sum"] for row in group) / count,
                    "observed": sum(row["positive_count"] for row in group) / count,
                    "count": count,
                })
        curves[name] = entries
    return {
        "records": data["records"], "outer_folds": len(data["folds"]),
        "exploratory": True, "models": data["summary"]["models"], "calibration": curves,
        "agreement": data["summary"]["agreement"],
        "disagreement_counts": data["summary"]["error_counts"],
    }


def verified_reliability():
    from pcos.reliability_bundle import load_verified

    reliability_study()
    root = run_directory(*RELIABILITY_BUNDLE)
    try:
        return load_verified(root, directory("reliability"))
    except FileNotFoundError:
        raise HTTPException(503, "The verified reliability demo export is missing. The original assessment is available.")
    except Exception:
        raise HTTPException(503, "The reliability export failed verification. Restore the trusted export and matching report.")


class FictionalAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    example_id: Literal["classification", "abstention"]
    explain: bool = Field(default=False, strict=True)


class ReliabilityDecision(BaseModel):
    state: Literal["positive", "negative", "abstained"]
    local_explanation: LocalExplanation | None = None


class SavableReliabilityDecision(ReliabilityDecision):
    receipt: str


def reliability_decision(saved, inputs, *, explain: bool) -> ReliabilityDecision:
    from pcos.reliability_bundle import estimate

    output = ReliabilityDecision(state=estimate(saved, inputs))
    if explain and output.state != "abstained":
        output.local_explanation = explain_logistic(saved, inputs)
    return output


@app.get("/api/reliability/examples")
def reliability_examples():
    manifest, _ = verified_reliability()
    return {
        "fold": manifest["fold"], "target_coverage": manifest["target_coverage"], "policy_version": manifest["schema"],
        "examples": [
            {"id": example["id"], "fields": [
                {"label": LABELS.get(name, name.replace("(Y/N)", "").strip()),
                 "value": (
                     {2: "Regular", 4: "Irregular"}.get(value, value) if name == "Cycle(R/I)"
                     else {0: "No", 1: "Yes"}.get(value, value) if "(Y/N)" in name else value
                 )}
                for name, value in example["inputs"].items()
            ]}
            for example in manifest["examples"]
        ],
    }


@app.post("/api/reliability/assess", response_model=ReliabilityDecision, response_model_exclude_unset=True)
def assess_reliability(request: FictionalAssessment):
    manifest, bundle = verified_reliability()
    inputs = next(example["inputs"] for example in manifest["examples"] if example["id"] == request.example_id)
    return reliability_decision(bundle, inputs, explain=request.explain)


@history_router.post("/run/reliability", response_model=SavableReliabilityDecision, response_model_exclude_unset=True)
def run_reliability_for_history(data: FictionalAssessment, request: Request):
    owner_id, token = authorize_run(request)
    manifest, saved = verified_reliability()
    inputs = next(example["inputs"] for example in manifest["examples"] if example["id"] == data.example_id)
    names = saved["features"]
    if not set(inputs).issubset(names) or any(
        name not in LABELS or (inputs.get(name) is not None and invalid_value(name, inputs[name]))
        for name in names
    ) or all(inputs.get(name) is None for name in names):
        raise HTTPException(503, "The fixed example does not match the verified reliability inputs.")
    output = reliability_decision(saved, inputs, explain=data.explain)
    missing = [name for name in names if inputs.get(name) is None]
    warnings = [issue(
        "missing", "imputation", missing,
        f"The fixed example leaves {len(missing)} inputs unknown. The saved reliability model uses its fitted imputer.",
    )] if missing else []
    snapshot = ReliabilitySnapshot(
        evaluated_at=int(time.time()), model_id="model.joblib", model_name=manifest["model"], scenario="symptoms",
        artifact_sha256=manifest["bundle_sha256"], report_sha256=manifest["report_sha256"],
        classification=output.state, inputs=snapshot_inputs(names, inputs),
        validation=Validation(version=manifest["schema"], can_predict=True, issues=warnings),
        example_id=data.example_id, fold=manifest["fold"], target_coverage=manifest["target_coverage"],
        policy_version=manifest["schema"],
    )
    return SavableReliabilityDecision(**output.model_dump(exclude_unset=True),
                                     receipt=issue_receipt(owner_id, token, snapshot))


app.include_router(history_router)
