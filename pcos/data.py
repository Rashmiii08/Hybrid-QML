"""Load the Kottarathil PCOS worksheet using explicit feature allowlists."""
import re
from pathlib import Path

TARGET = "PCOS (Y/N)"
SYMPTOMS = (
    "Age (yrs)", "Weight (Kg)", "Height(Cm)", "BMI", "Cycle(R/I)",
    "Cycle length(days)", "Weight gain(Y/N)", "hair growth(Y/N)",
    "Skin darkening (Y/N)", "Hair loss(Y/N)", "Pimples(Y/N)",
    "Fast food (Y/N)", "Reg.Exercise(Y/N)",
)
CLINICAL = SYMPTOMS + (
    "Blood Group", "Pulse rate(bpm)", "RR (breaths/min)", "Hb(g/dl)",
    "Hip(inch)", "Waist(inch)", "Waist:Hip Ratio", "FSH(mIU/mL)",
    "LH(mIU/mL)", "FSH/LH", "TSH (mIU/L)", "AMH(ng/mL)", "PRL(ng/mL)",
    "Vit D3 (ng/mL)", "PRG(ng/mL)", "RBS(mg/dl)", "BP _Systolic (mmHg)",
    "BP _Diastolic (mmHg)", "Follicle No. (L)", "Follicle No. (R)",
    "Avg. F size (L) (mm)", "Avg. F size (R) (mm)", "Endometrium (mm)",
)
# Keep measurements that overlap with diagnostic criteria in a separate cohort.
DIAGNOSTIC_FEATURES = frozenset({
    "AMH(ng/mL)", "Follicle No. (L)", "Follicle No. (R)",
    "Avg. F size (L) (mm)", "Avg. F size (R) (mm)", "Endometrium (mm)",
})
CATEGORY_VALUES = {
    "Cycle(R/I)": (2, 4),
    "Blood Group": tuple(range(11, 19)),
    **{name: (0, 1) for name in SYMPTOMS if "(Y/N)" in name},
}
# Published workbook uses coded categories in otherwise numeric columns.
# Cycle code 5, invalid binary flags, and nonnumeric cells become missing.


def key(name):
    return re.sub(r"\s+", "", str(name)).casefold()


def load_data(path, sheet=None):
    import numpy as np
    import pandas as pd

    path = Path(path)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        with pd.ExcelFile(path) as book:
            if sheet is None:
                candidates = [
                    name for name in book.sheet_names
                    if key(TARGET) in {key(c) for c in book.parse(name, nrows=0)}
                ]
                if len(candidates) != 1:
                    raise ValueError(f"Choose a worksheet with --sheet. Available: {book.sheet_names}")
                sheet = candidates[0]
            raw = book.parse(sheet)
            sheets = book.sheet_names
    elif path.suffix.lower() == ".csv":
        raw = pd.read_csv(path)
        sheets = []
    else:
        raise ValueError("Use an XLSX, XLS or CSV dataset.")
    raw = raw.dropna(how="all")
    columns = {key(name): name for name in raw.columns}
    if len(columns) != len(raw.columns):
        raise ValueError("Column names are ambiguous after whitespace normalization.")
    if key(TARGET) not in columns:
        raise ValueError(f"Missing target column {TARGET}.")
    labels = pd.to_numeric(raw[columns[key(TARGET)]], errors="coerce")
    if not labels.isin([0, 1]).all() or labels.nunique() != 2:
        raise ValueError("Target must contain both classes and only the codes 0 and 1.")
    available = [name for name in CLINICAL if key(name) in columns]
    frame = raw[[columns[key(name)] for name in available]].copy()
    frame.columns = available
    frame = frame.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    for name, values in CATEGORY_VALUES.items():
        if name in frame:
            frame[name] = frame[name].where(frame[name].isin(values))
    frame = frame.dropna(axis=1, how="all")
    if len(frame.columns) < 2:
        raise ValueError("At least two recognized PCOS features with values are required.")
    repeated_ids = {}
    for identifier in ("Sl. No", "Patient File No."):
        column = columns.get(key(identifier))
        if column is not None:
            identifiers = raw[column].dropna().astype(str).str.strip()
            repeated_ids[identifier] = int(identifiers.duplicated().sum())
    combined = frame.assign(**{TARGET: labels.astype(int)})
    duplicates = int(combined.duplicated().sum())
    combined = combined.drop_duplicates()
    if combined.drop(columns=TARGET).duplicated().any() or any(repeated_ids.values()):
        raise ValueError("Repeated patient identifiers or conflicting records require source review.")
    y = combined.pop(TARGET).reset_index(drop=True)
    frame = combined.reset_index(drop=True)
    numeric = frame.drop(columns=list(CATEGORY_VALUES), errors="ignore")
    quartiles = numeric.quantile([.25, .75])
    iqr = quartiles.loc[.75] - quartiles.loc[.25]
    outliers = ((numeric < quartiles.loc[.25] - 1.5 * iqr) |
                (numeric > quartiles.loc[.75] + 1.5 * iqr)).sum()
    report = {
        "source": path.name, "sheet": sheet, "sheets": sheets,
        "raw_records": len(raw), "raw_columns": list(raw.columns),
        "raw_types": raw.dtypes.astype(str).to_dict(),
        "raw_missing": raw.isna().sum().to_dict(), "duplicate_records": duplicates,
        "repeated_identifiers": repeated_ids, "records": len(frame),
        "classes": {str(k): int(v) for k, v in y.value_counts().items()},
        "missing": frame.isna().sum().to_dict(), "outliers": outliers.to_dict(),
        "correlation": numeric.corr().round(3).astype(object).where(
            numeric.corr().notna(), None).to_dict(),
        "excluded_columns": [
            str(c) for c in raw if key(c) not in {key(TARGET), *(key(n) for n in frame)}
        ],
    }
    return frame, y, report
