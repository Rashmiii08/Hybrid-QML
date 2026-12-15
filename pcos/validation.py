"""Versioned checks for fictional inputs, independent of preprocessing and training."""
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite
from numbers import Real
from typing import Literal

from pcos.data import CATEGORY_VALUES, DIAGNOSTIC_FEATURES
from pcos.input_fields import LABELS

VERSION = "qureva-input-v1"
Kind = Literal["invalid", "conflict", "outside", "unsupported", "missing", "unusual", "context"]


@dataclass(frozen=True)
class Reference:
    title: str
    url: str
    context: str


@dataclass(frozen=True)
class Issue:
    kind: Kind
    code: str
    fields: list[str]
    message: str
    blocking: bool
    reference: Reference | None = None


@dataclass(frozen=True)
class Validation:
    version: str
    can_predict: bool
    issues: list[Issue]


# These educational comparisons never decide whether an input is supported.
PULSE = Reference(
    "American Heart Association · Resting heart rate",
    "https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse",
    "Adults at rest, calm and feeling well. Activity, fitness and medication matter.",
)
VITALS = Reference(
    "MedlinePlus · Vital signs",
    "https://medlineplus.gov/ency/article/002341.htm",
    "Average healthy adult at rest. Age, activity and measurement conditions matter.",
)
LAB = Reference(
    "MedlinePlus · Understanding laboratory results",
    "https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/",
    "Use the reporting laboratory’s interval, units, assay and collection conditions.",
)
GUIDELINE = Reference(
    "International PCOS guideline · 2023",
    "https://doi.org/10.1210/clinem/dgad463",
    "Age, assay and ultrasound method affect interpretation. Adult recommendations do not transfer to adolescents.",
)

AGE = "Age (yrs)"
PULSE_FIELD = "Pulse rate(bpm)"
RESPIRATION = "RR (breaths/min)"
SYSTOLIC, DIASTOLIC = "BP _Systolic (mmHg)", "BP _Diastolic (mmHg)"
POSITIVE = {
    AGE, "Height(Cm)", "Weight (Kg)", "BMI", PULSE_FIELD, RESPIRATION, SYSTOLIC, DIASTOLIC,
    "Hip(inch)", "Waist(inch)", "Waist:Hip Ratio", "Hb(g/dl)", "RBS(mg/dl)",
}
COUNTS = {"Follicle No. (L)", "Follicle No. (R)"}
LABS = {
    "Hb(g/dl)", "FSH(mIU/mL)", "LH(mIU/mL)", "FSH/LH", "TSH (mIU/L)", "PRL(ng/mL)",
    "Vit D3 (ng/mL)", "PRG(ng/mL)", "RBS(mg/dl)", "AMH(ng/mL)",
}


def issue(kind: Kind, code: str, fields: list[str], message: str, reference=None) -> Issue:
    blocking = kind in {"invalid", "conflict", "outside", "unsupported"} or code == "all_missing"
    return Issue(kind, code, fields, message, blocking, reference)


def report(issues: list[Issue]) -> Validation:
    return Validation(VERSION, not any(item.blocking for item in issues), issues)


def training_bounds(bundle, field):
    bounds = (bundle.get("observed_range") or {}).get(field)
    if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
        return None
    try:
        if all(isfinite(x) for x in bounds) and bounds[0] <= bounds[1]:
            return bounds
    except (TypeError, OverflowError):
        return None
    return None


def invalid_value(name, value):
    if isinstance(value, bool) or not isinstance(value, Real):
        return "number", "Use a finite number or leave the field blank."
    try:
        if not isfinite(value):
            return "nonfinite", "Use a finite number or leave the field blank."
    except OverflowError:
        return "nonfinite", "Use a finite number in the displayed units."
    if name in CATEGORY_VALUES:
        if value not in CATEGORY_VALUES[name]:
            return "category", "Choose an available category or select Unknown."
    elif name in POSITIVE and value <= 0:
        return "positive", "Enter a value greater than zero or leave this measurement blank."
    elif value < 0:
        return "negative", "Enter a nonnegative value or leave this measurement blank."
    elif name in COUNTS and not float(value).is_integer():
        return "count", "A follicle count must be a whole number."
    return None


def consistency(values):
    if SYSTOLIC in values and DIASTOLIC in values and values[SYSTOLIC] <= values[DIASTOLIC]:
        yield issue("conflict", "bp_order", [SYSTOLIC, DIASTOLIC],
                    "Systolic pressure must exceed diastolic pressure. Check the two readings and their order.", VITALS)

    # Half a unit in the last displayed decimal permits ordinary rounding.
    # Decimal arithmetic also handles finite inputs outside the model's range.
    for result, numerator, denominator, places, code, formula in (
        ("BMI", "Weight (Kg)", "Height(Cm)", 1, "bmi_mismatch", "weight in kg ÷ height in metres squared"),
        ("Waist:Hip Ratio", "Waist(inch)", "Hip(inch)", 2, "waist_hip_mismatch", "waist ÷ hip, both in inches"),
        ("FSH/LH", "FSH(mIU/mL)", "LH(mIU/mL)", 2, "fsh_lh_mismatch", "FSH ÷ LH in matching units"),
    ):
        if result not in values or denominator not in values:
            continue
        if values[denominator] == 0:
            yield issue("conflict", "zero_denominator", [denominator, result],
                        f"{LABELS[result]} is undefined when the denominator is zero. Check both fields.")
            continue
        if numerator not in values:
            continue
        divisor = Decimal(str(float(values[denominator])))
        if result == "BMI":
            divisor = (divisor / 100) ** 2
        expected = Decimal(str(float(values[numerator]))) / divisor
        entered = Decimal(str(float(values[result])))
        if abs(entered - expected) > Decimal(5).scaleb(-places - 1):
            yield issue("conflict", code, [result, numerator, denominator],
                        f"Check {LABELS[result]}. This field uses {formula}. "
                        "Review the units and entries or leave the derived field blank if unknown.")


def context(values):
    # A missing age does not establish adulthood. Phrase the comparison conditionally.
    if AGE not in values or values[AGE] >= 18:
        if PULSE_FIELD in values and not 60 <= values[PULSE_FIELD] <= 100:
            yield issue("unusual", "resting_pulse", [PULSE_FIELD],
                        "For an adult at rest, this is outside the usual 60–100 bpm. A lower pulse can occur "
                        "with athletic training or some medicines. Check activity, timing and units. "
                        "This comparison cannot determine personal safety.", PULSE)
        if RESPIRATION in values and not 12 <= values[RESPIRATION] <= 18:
            yield issue("unusual", "resting_respiration", [RESPIRATION],
                        "For a healthy adult at rest, this is outside the MedlinePlus example of 12–18 breaths/min. "
                        "Check activity, timing and units.", VITALS)
    elif PULSE_FIELD in values or RESPIRATION in values:
        yield issue("context", "age_context", [k for k in (PULSE_FIELD, RESPIRATION) if k in values],
                    "Adult resting comparisons do not apply here. Pediatric interpretation requires clinical review.", VITALS)
    pressure = [k for k in (SYSTOLIC, DIASTOLIC) if k in values]
    if pressure:
        yield issue("context", "pressure_context", pressure,
                    "Use readings from the same measurement in mmHg. Posture, rest and measurement technique "
                    "affect interpretation. Review the pair in clinical context.", VITALS)
    labs = [k for k in values if k in LABS]
    if labs:
        yield issue("context", "laboratory", labs,
                    "No universal laboratory interval is applied. Check the reporting lab’s units, assay, "
                    "sample timing and reference interval with a clinician. Random glucose is distinct from fasting glucose.", LAB)
    scans = [k for k in values if k in DIAGNOSTIC_FEATURES]
    if scans:
        yield issue("context", "diagnostic", scans,
                    "These diagnostic-assisted measurements need clinical review. AMH and ultrasound findings "
                    "depend on age and method and cannot establish PMOS here.", GUIDELINE)
    for side in ("L", "R"):
        count, size = f"Follicle No. ({side})", f"Avg. F size ({side}) (mm)"
        if values.get(count) == 0 and values.get(size, 0) > 0:
            yield issue("context", "follicle_context", [count, size],
                        "Check which follicles the average describes. A positive size with a zero count "
                        "requires review of the scan’s counting and measurement methods.", GUIDELINE)
    if "Cycle length(days)" in values:
        yield issue("context", "cycle_definition", ["Cycle length(days)"],
                    "The workbook does not define whether days mean bleeding duration or cycle interval. "
                    "Zero is ambiguous. Leave this blank if the meaning is uncertain.")
    zeros = [k for k in values if values[k] == 0 and (k in LABS or k in DIAGNOSTIC_FEATURES - COUNTS)]
    if zeros:
        yield issue("context", "zero_context", zeros,
                    "Confirm that zero was measured. A missing, unmeasured or below-detection result needs review. "
                    "Leave unknowns blank instead of using zero.")


def validate_inputs(bundle, inputs) -> Validation:
    """Check one exact saved input schema. Never mutate inputs, infer corrections or call a model."""
    fields = bundle["features"]
    if set(inputs) != set(fields):
        return report([issue("invalid", "schema", [name for name in fields if name not in inputs],
                             "Provide exactly the selected model’s fields. Use null for unknowns.")])
    missing = [name for name in fields if inputs[name] is None]
    if len(missing) == len(fields):
        return report([issue("missing", "all_missing", missing, "Enter at least one fictional value before running the model.")])

    issues = []
    supplied = {}
    for name in fields:
        value = inputs[name]
        if value is None:
            continue
        error = invalid_value(name, value)
        if error:
            code, message = error
            issues.append(issue("invalid", code, [name], message))
            continue
        supplied[name] = value
        bounds = training_bounds(bundle, name)
        if bounds is None:
            issues.append(issue("unsupported", "no_bounds", [name],
                                "This model has no usable training bounds for the entry. Its support cannot be checked."))
        elif not bounds[0] <= value <= bounds[1]:
            issues.append(issue("outside", "outside_training", [name],
                                f"This model observed {bounds[0]:.10g}–{bounds[1]:.10g} in training. "
                                "The prototype withholds classification outside that span. "
                                "Review the entry in the displayed units."))

    issues.extend(consistency(supplied))
    issues.extend(context(supplied))
    if missing:
        issues.append(issue("missing", "imputation", missing,
                            f"The saved model fills {len(missing)} of {len(fields)} inputs "
                            "with estimates fitted on training data. Consistency checks use the supplied values."))
    return report(issues)
