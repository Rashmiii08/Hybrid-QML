"""Shared paths and startup settings for the local and hosted web application."""

import os
from pathlib import Path

RUNS = {
    "benchmark": ("PCOS_RUN_DIR", "pcos", None),
    "learning": ("PCOS_STUDY_DIR", "pcos_qsvc_study", "pcos-qsvc-study-v1"),
    "qamo": ("PCOS_QAMO_DIR", "pcos_qamo_fs", "pcos-qamo-v1"),
    "repeated": ("PCOS_QAMO_REPEATED_DIR", "pcos_qamo_repeated_cv", "pcos-qamo-repeated-v1"),
    "classical": ("PCOS_CLASSICAL_STUDY_DIR", "pcos_classical_study", "pcos-classical-study-v1"),
    "reliability": ("PCOS_RELIABILITY_STUDY_DIR", "pcos_reliability_study", "pcos-reliability-v1"),
}
RELIABILITY_BUNDLE = ("PCOS_RELIABILITY_BUNDLE_DIR", "pcos_reliability_demo")


def run_directory(variable: str, name: str) -> Path:
    default = Path(os.getenv("QUREVA_RUNS_DIR", "runs")) / name
    return Path(os.getenv(variable, str(default))).resolve()


def guest_only() -> bool:
    return os.getenv("QUREVA_GUEST_ONLY", "0").strip().lower() not in {"", "0", "false", "no"}


def cache_limit(variable: str, default: int) -> int:
    value = int(os.getenv(variable, str(default)))
    if not 1 <= value <= default:
        raise ValueError(f"{variable} must be between 1 and {default}.")
    return value
