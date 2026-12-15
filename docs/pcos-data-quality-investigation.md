# PCOS workbook data-quality investigation

Both **13 bpm** and **18 bpm** are stored as numeric pulse values in the
original workbook. Their origin cannot be determined from the workbook.
The other **539 of 541** pulse values are between 70 and 82 bpm. All six
original models that use pulse were fitted with both low entries. Their
minimum–maximum checks therefore accept many values in the empty interval
between 18 and 70, including 45 and 60 bpm.

## Verified source and scope

The SHA-256 of `PCOS_data_without_infertility.xlsx` was verified before
reading cells. It matched `runs/pcos/report.json`, the five other study
reports, and the reliability demo manifest.

```text
b663ec9f491be419718e0935eb1c5b6c4923b527282230a73cfc9aca8533f742
```

`Full_new` contains 541 data records and 45 columns. The investigation used
its source cells and the `Instructions` sheet. It reports column-level
distributions and aggregate partition counts.

| Evidence from the workbook | What remains unknown |
|---|---|
| The exact header is `"Pulse rate(bpm) "`, including a trailing space. All 541 entries are numeric constants with Excel’s General format. The respiratory header specifies breaths/min. | Counting interval, device, posture, rest or exercise, and any true reading behind a questionable entry. |
| Row 3 of `Instructions` directs contributors to use the units in the column headers. Both pressure headers specify mmHg. Row 15 says to enter systolic and diastolic separately. | Whether all source sites followed those units and paired readings from the same measurement. |
| `Cycle length(days)` names a unit. `Cycle(R/I)` stores numeric codes. | Whether length measures bleeding duration or the interval between cycles, what zero represents, and the original codebook for regularity. |
| Row 18 of `Instructions` defines RBS as random glucose. The glucose header gives mg/dL. Other lab units come from the individual headers. | Definitions of PRG and the vitamin D analyte, which assays and specimens were used, and rules for below-detection or missing values. |

The inspected measurement columns have no cell notes or Excel validation
rules explaining the anomalies. The workspace gateway refused access to
the Kaggle dataset page and the clinical reference pages, so no external
data dictionary or source measurement logs could be checked here.
The adult resting comparisons below describe the existing application
guidance. They cannot establish the context in which the workbook values
were measured.
[Kaggle dataset](https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos)
· [AHA pulse guidance](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse)
· [MedlinePlus vital signs](https://medlineplus.gov/ency/article/002341.htm)
· [MedlinePlus lab results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/)

## Aggregate findings

### Pulse

There are **541 finite values**, **0 blanks**, **0 nonnumeric cells**, and
**11 distinct values**, all whole numbers. Percentiles below use linear
interpolation on the numeric observations.

| Percentile | 0 | 1 | 5 | 25 | 50 | 75 | 95 | 99 | 100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Pulse (bpm) | 13 | 70 | 70 | 72 | 72 | 74 | 80 | 80 | 82 |

| Pulse (bpm) | 13 | 18 | 70 | 72 | 73 | 74 | 75 | 76 | 78 | 80 | 82 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Records | 1 | 1 | 45 | 273 | 17 | 101 | 7 | 4 | 60 | 29 | 3 |

- **No value from 19 through 69 bpm** occurs. The largest adjacent gap
  is 52 bpm, from 18 to 70. Within the 70–82 cluster, adjacent observed
  values are at most 2 bpm apart.
- Two low entries are 0.37% of observations. The value 72 accounts for
  50.46%. This concentration could reflect measurement or recording practice.
  The workbook does not document the reason.
- Among the two low-pulse records, none has a respiratory reading in the
  main pulse cluster, and neither pulse equals the corresponding blood-group
  code. These checks give no support to a simple pulse/respiration swap or a
  same-record copy from the blood-group field. A true measurement, a different
  counting interval, and other recording or transcription issues remain
  unresolved.
- The loader’s 1.5×IQR screen flags 94 pulse observations. It includes
  both low entries and 92 observations at 78, 80 or 82, including all
  60 readings of 78. This is a distribution summary and would be a poor
  automatic deletion rule for these concentrated values.

### Respiration, blood pressure and cycle fields

| Field | Numeric / blank | Min | Median | P95 | Max | Evidence for review |
|---|---:|---:|---:|---:|---:|---|
| Respiratory rate (breaths/min) | 541 / 0 | 16 | 18 | 22 | 28 | Counts by reading are 16 (12), 18 (271), 19 (1), 20 (185), 22 (58), 24 (11), 26 (1), 28 (2). There is no pulse-like gap. The 258 readings above the app’s adult resting example of 18 need measurement context. |
| Systolic pressure (mmHg) | 541 / 0 | 12 | 110 | 120 | 140 | One value at 12, followed by the next distinct value at 100. There are 517 entries at 110 or 120. |
| Diastolic pressure (mmHg) | 541 / 0 | 8 | 80 | 80 | 100 | One value at 8, followed by the next distinct value at 60. There are 538 entries at 70 or 80. |
| Cycle length (days) | 541 / 0 | 0 | 5 | 7 | 12 | One zero and no ones. All other values are 2–12, with 276 at five days. The distribution could describe bleeding duration. It does not establish the source definition. |
| Cycle regularity (code) | 541 / 0 | — | — | — | — | 390 values of 2, 150 of 4, and one of 5. The project displays 2 as regular and 4 as irregular. The source meaning of 5 is unverified. |

All 541 pressures are paired in the sheet. The two column minima occur in
**different records**. One pair has systolic pressure below diastolic, and
none have equal readings. A different unit or dropped digit could contribute
to a low value. The labels, marginal frequencies, and ordering check cannot
identify the intended readings.

### Laboratory measurements

Percentiles and extrema here describe `Full_new`. The units are as stated in
the headers. AMH has one nonempty text cell that cannot be parsed as a number.
All other audited lab fields have 541 numeric values. None has a blank
source cell.

| Field | Numeric | Min | Median | P95 | Max | Review evidence |
|---|---:|---:|---:|---:|---:|---|
| Hemoglobin (g/dL) | 541 | 8.5 | 11 | 12.7 | 14.8 | The lowest value merits interpretation with the specimen and applicable reference interval. |
| FSH (mIU/mL) | 541 | 0.21 | 4.85 | 9.14 | 5052 | One value at 5052. The next highest is 65.4. |
| LH (mIU/mL) | 541 | 0.02 | 2.3 | 7.47 | 2018 | One value at 2018. The next highest is 14.69. |
| FSH/LH (unitless) | 541 | 0.002146 | 2.169 | 12.762 | 1372.826 | The next highest values are 327 and 61.875. Ratios can amplify a small denominator or a suspect numerator. |
| TSH (mIU/L) | 541 | 0.04 | 2.26 | 6.66 | 65 | One value at 65, above the next highest of 25.91. |
| AMH (ng/mL) | 540 | 0.1 | 3.7 | 17.615 | 66 | One unparseable entry. The largest numeric value is 66, above the next highest of 32. |
| Prolactin (ng/mL) | 541 | 0.4 | 21.92 | 46.05 | 128.24 | The upper tail requires specimen, assay and collection context. |
| Vitamin D3 (ng/mL) | 541 | 0 | 25.9 | 56.2 | 6014.66 | Both 5418.6 and 6014.66 are separated from the next highest value of 90. One zero needs an explanation. |
| PRG (ng/mL) | 541 | 0.047 | 0.32 | 0.88 | 85 | The two highest values are 25.3 and 85. The workbook does not expand PRG. |
| Random glucose (mg/dL) | 541 | 60 | 100 | 130 | 350 | The two highest values are 225 and 350. Check meal timing, specimen type and units before interpretation. |

The FSH/LH column contains 532 `DIVIDE` formulas referencing same-record
FSH and LH and nine numeric constants. All 541 stored ratios were readable
as numbers. Recomputing FSH ÷ LH found
two disagreements above the app’s absolute rounding tolerance of 0.005.
Both occur in numeric constants, and both differences are at most 0.05.
All recorded LH denominators are positive. The very large FSH observation
has an arithmetically consistent ratio. That verifies a calculation and
leaves the original measurement unresolved.

### Confirmed discrepancies and suspected issues

| Status | Finding | What the evidence supports |
|---|---|---|
| Confirmed type or coding conflict | One nonnumeric AMH cell and one cycle code outside the project codebook | The loader treats both as missing. Whether either is an intentional source marker needs clarification. |
| Confirmed internal discrepancy | One reversed pressure pair and two ratios beyond the software tolerance | Review source measurements and precision. The check cannot identify the wrong value or the intended replacement. |
| Confirmed stored values, cause unresolved | Pulse 13 and 18, isolated pressure minima, and separated lab tail observations | Each is present in the source sheet. A device record, collection form or lab report would be needed to confirm measurement, unit or entry error. |
| Unresolved definition | Cycle length, zeros, PRG and the vitamin D analyte | Clarify definitions and missing or below-detection conventions before interpreting them. |

## Impact on existing models

The [loader](../pcos/data.py) normalizes headers, coerces numeric cells,
masks unknown category codes and reports IQR flags. It retains finite
outlying measurements. It retains zero cycle length and reads the stored
ratio values without recomputing them. The [benchmark pipelines](../pcos/models.py)
fit imputers and scalers on training data. These transformations leave
suspect numeric values in the learning process. The [input validator](../pcos/validation.py)
runs at demonstration time, after training and the reported evaluations.

### Where the source anomalies entered the original benchmark

I reconstructed the seed-42 stratified 405/136 split and its 96/36 matched
subsets. All 57 saved feature lists agreed with their report and fitted
selector. Their observed bounds matched the reconstructed fit partitions.
Saved evaluation label sequences matched the reconstructed evaluation
partitions in memory. [Training and split code](../pcos/train.py)

| Audit flag or exact value | Full workbook | 405 fit | 136 evaluation | 96 matched fit | 36 matched evaluation |
|---|---:|---:|---:|---:|---:|
| Pulse below 70 bpm | 2 | 2 | 0 | 0 | 0 |
| Respiration at least 24 breaths/min | 14 | 11 | 3 | 1 | 1 |
| Systolic minimum of 12 mmHg | 1 | 1 | 0 | 1 | 0 |
| Diastolic minimum of 8 mmHg | 1 | 1 | 0 | 1 | 0 |
| Reversed pressure pair | 1 | 1 | 0 | 1 | 0 |
| Zero cycle length | 1 | 1 | 0 | 1 | 0 |
| Unrecognized cycle code | 1 | 1 | 0 | 0 | 0 |
| FSH of 5052 mIU/mL | 1 | 1 | 0 | 1 | 0 |
| LH of 2018 mIU/mL | 1 | 0 | 1 | 0 | 1 |
| FSH/LH arithmetic discrepancy | 2 | 2 | 0 | 1 | 0 |
| TSH of 65 mIU/L | 1 | 1 | 0 | 0 | 0 |
| Nonnumeric AMH cell | 1 | 1 | 0 | 0 | 0 |
| AMH of 66 ng/mL | 1 | 1 | 0 | 0 | 0 |
| Vitamin D3 above 90 ng/mL | 2 | 1 | 1 | 0 | 0 |
| Zero vitamin D3 | 1 | 0 | 1 | 0 | 0 |
| PRG at least 25.3 ng/mL | 2 | 1 | 1 | 0 | 0 |
| PRL of 128.24 ng/mL | 1 | 0 | 1 | 0 | 1 |
| Random glucose at least 225 mg/dL | 2 | 1 | 1 | 0 | 1 |

The matched columns are subsets of the full fit and evaluation partitions.
The flag limits summarize observed tails. They are audit queries only.
A flagged measurement enters the final classifier only when the model
selects that field. The matched models selected none of the vital signs
or labs above. Among the original models with those inputs,
LH 2018, vitamin D3 6014.66, PRG 85, PRL 128.24 and random glucose 350
occur in the full evaluation partition. This explains why their values
can exceed the saved training bounds. The original full evaluation has
no pulse below 70 bpm, so it provides no performance estimate for
fictional examples such as 45 or 60 bpm.

### Saved models that use the fields

| Artifacts | Direct feature use |
|---|---|
| Six original `{clinical,diagnostic_assisted}-classical-{logistic-regression,svm,random-forest}-all.joblib` bundles | Each uses pulse, respiration, both pressures, both cycle fields and the nine audited labs common to the scenarios. The three diagnostic-assisted bundles also use AMH. These are the only original bundles that use those vitals or labs. |
| Three original `symptoms-classical-{logistic-regression,svm,random-forest}-all.joblib` bundles | Each uses cycle length and cycle regularity. |
| Original reduced-budget models | Cycle regularity is selected by each of the three classical families at budgets 4, 6 and 8 for symptoms and clinical models, and at 6 and 8 for diagnostic-assisted models. The 4-feature matched RBF SVM and QSVC also use it in the symptoms and clinical scenarios. None selects cycle length, the audited vital signs or the audited labs. |
| `pcos_classical_study/symptoms-demo.joblib` and `diagnostic_assisted-demo.joblib` | Both full-workbook RBF SVM exports select cycle regularity. The symptom export also selects cycle length. Their final estimators take none of the audited vital signs or lab fields. In the diagnostic-assisted study, 22 of 40 reported outer fits select at least one of these vital or lab fields, including three with pulse. The full candidate set was available to feature selection. |
| `pcos_reliability_demo/model.joblib` | The exported 13-input logistic model uses both cycle fields and no vitals or labs. The zero-length case is in its evaluation partition. The unrecognized cycle code is in the calibration partition and is handled as missing. The model fit contains neither case. |

The separate QSVC learning-curve, QAMO-FS, repeated-CV and reliability studies
offered symptom features only. Their reports have no vital or lab predictor
in these scenarios. Cycle fields still matter. Among the saved comparison
rows, cycle length was selected in 0 of 6 learning-curve configurations,
45 of 111 initial QAMO-FS results, and 3 of 25 repeated-CV results. The
reliability study’s matched subset did not select cycle length. The study’s
full symptom baselines still used it.

For the nine original all-feature classical bundles, the saved numeric
imputer statistics and scaler means and scales matched the values
calculated from the fit partition. In particular, the six pulse scalers
use a mean of **73.183 bpm** and a population standard deviation of
**4.851 bpm**. The descriptive statistics restricted to the 403 fit
observations in the main cluster are **73.469** and **2.651 bpm**.
The low entries materially affect scaling. Effects on classifications,
coefficients and research metrics remain unmeasured. Fields excluded from
the final estimator could still have influenced the feature-selection search.

## Recommended data-quality policy

1. **Preserve provenance.** Keep the SHA-matched workbook and existing runs as
   the reference version. Record issue class, field, source evidence and
   reviewer disposition in a restricted audit log. Publish aggregate counts
   only. Apply source-confirmed corrections to a separate, versioned derivative
   with the original units and conversion documented.
2. **Resolve definitions before interpreting values.** Ask the owner to check
   flagged entries against collection forms and instrument or laboratory
   records. Confirm any unit conversion, decimal entry, column mapping,
   missing marker and assay before changing a value. Preserve the uncertainty
   when records cannot be obtained.
3. **Predefine sensitivity analyses for unresolved fields.** A future study
   can compare the historical data with a version that marks pre-specified
   unresolved cells as unknown and with a version that omits poorly defined
   predictors. Keep corrected, suspect and unknown statuses distinguishable.
   Check whether exclusion would concentrate in a class, site or cohort.
   Fit imputation, scaling, feature selection and all learned flags inside
   the training folds. Use paired evaluations and disclose the prior use
   of this workbook.

### Improve detection of inputs poorly supported by the training data

The current bounds are a useful first check for extrapolation. They miss
large gaps and rare pockets inside a range. These examples were verified
by calling the existing validator with fictional inputs against the saved
clinical Logistic Regression bundle. Distance is to the nearest recorded
value in its 405-record fit partition.

| Fictional pulse | Nearest-fit distance | Current behavior |
|---|---:|---|
| 45 bpm | 25 bpm | Adult resting advisory. The bounds permit inference. |
| 60 bpm | 10 bpm | No pulse advisory. The bounds permit inference. |
| 100 bpm | 18 bpm | The value meets the upper boundary of the adult resting example. The 82 bpm training maximum blocks inference. |

- **Add a measure of local training support.** For each numeric input, save
  the number of observed training values within a neighborhood set using
  measurement resolution and a training-only validation procedure. Combine
  that count with distance to neighboring observations or a check for large
  empty gaps between adequately populated regions. For categories, use
  training frequencies. This approach can distinguish a dense cluster from
  an isolated stored value such as 13. It can also distinguish a small
  rounding gap from the large gap containing 45 and 60.
- **Separate medical context from model support.** Report validity,
  measurement context and empirical support as distinct findings. Use an
  explicit insufficient-support status for fictional inference when a
  validated support rule fails. Retain a separate unknown status when too
  few measurements are supplied. Estimate support from observed values,
  since imputed values can make a sparse record appear ordinary. Consider
  checking combinations of inputs only after the simpler checks are
  evaluated, especially given 541 records and limited subgroup coverage.
- **Validate any new gate before use.** Predefine the support method,
  resolution and candidate thresholds. Choose thresholds with training-only
  validation. Score each validation observation against a reference set
  that excludes it. Freeze the thresholds before evaluation and report
  overall and class-specific coverage, sensitivity, specificity and
  retained-case performance with uncertainty. Account for both within-range
  gaps and values beyond the bounds. Evaluate the gate on a new cohort
  before any claim of generalization.

## Questions for the dataset owner and clinical reviewer

1. Can the source team verify whether the 13 and 18 pulse entries are beats
   per minute, counts over shorter intervals, or transcription problems?
   Were pulse and respiration taken at rest and with which protocol?
2. What are the original units and paired readings for the pressure minima
   and the reversed pair? Was either field populated from a differently
   formatted source?
3. What start and end events define cycle length? Does zero denote no
   bleeding, a missing value, or another state? How should source code 5
   be interpreted?
4. Can the labs verify the extreme FSH, LH and vitamin D readings and the
   PRG analyte, dose or specimen context, units, decimal conventions, assay
   limits, and handling of AMH text or below-detection results? Were FSH and
   LH measured from the same sample before computing their ratio?
5. Which flagged values can be resolved from documented evidence? Which
   fields have sufficient source and clinical context for a new validation
   study using a separate dataset?

## Verification

The audit inspected the 57 original bundles, both classical optimization
exports, and the reliability export. The reliability manifest hashes
matched its bundle and study report. The review used saved model metadata
and aggregate statistics without fitting a classifier or calling patient
inference. The source workbook and all 77 run files passed before-and-after
SHA-256 checks.

The targeted Python run passed **21 tests** in 4.31 seconds with one
existing Starlette/AnyIO deprecation warning. It covered loading, source
sheet selection, pulse advisories, cross-field consistency, missing bounds
and blocked inference using fictional inputs. Reproduce the same selection
from the checkout root with the project’s Python environment.

```text
python -m pytest -q tests/test_platform.py tests/test_input_safety.py -k "schema_and_labels or workbook_sheet_detection or adult_resting_pulse_guidance or conflicts_are_checked or zero_lh or context_is_disclosed or adult_resting_reference or missing_bounds or blocked_prediction_returns"
```

For the workbook findings, open `Full_new` directly for source cell types
and original codes, then compare it with `load_data(path, sheet="Full_new")`
for the numeric values passed downstream. Compute counts with
`value_counts(dropna=False)` and sort by value. Use linear-interpolated
quantiles and adjacent differences between sorted distinct numeric values.
The original split is reproducible with `full_split(labels)` and
`subset(indices, labels, limit)` using limits 96 and 36. Compare observed
bounds and fitted scaler metadata against those partitions.
