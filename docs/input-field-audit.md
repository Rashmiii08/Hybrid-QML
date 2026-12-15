# Qureva AI · PMOS assessment field audit

The assessment uses the original PCOS workbook and saved research classifiers.
This inventory covers the **36 editable predictors** across the 57 original
models. It applies to fictional examples. It does not establish a diagnosis,
personal risk, safe measurements or evidence of prospective early detection.

## What a pulse of 45 means in this application

Six models use pulse. Each has saved training bounds of **13–82 bpm**. The
workbook contains observations at 13 and 18 and none between 19 and 69. A value
of 45 passes a minimum–maximum check despite falling in that gap. The separate
adult resting comparison flags it for context. Fitness, medication, sleep and
measurement conditions can matter. The software cannot establish why a value
is unusual or assess a person's safety.

| Fictional pulse | Adult resting comparison [A] | Saved model support in this run |
|---|---|---|
| 45 bpm | Below the common adult resting interval. Check context and units. | Within the extrema. Retain the warning. |
| 60 bpm | At the lower reference boundary. | Within the extrema. |
| 100 bpm | At the upper reference boundary. | Above the training maximum. Withhold classification for this model. |

An interval check describes only the extremes of historical observations.
It cannot measure local sample density, representativeness, clinical
plausibility or accuracy for one input. The same distinction applies to
respiration, blood pressure and laboratory fields.

## Provenance and scope

The supplied `PCOS_data_without_infertility.xlsx` matched the benchmark report
SHA-256 `b663ec9f491be419718e0935eb1c5b6c4923b527282230a73cfc9aca8533f742`.
The audit used the `Instructions` and `Full_new` worksheets, the saved
`runs/pcos/report.json` and the 57 local Joblib bundles. For each bundle the
ordered feature keys agreed with both the report and the fitted selector. The
intervals below come from the saved training partitions, across only the
models that selected each field. No row-level values or identifiers are needed
to use this inventory.

- `Full_new` contains 541 records and 45 worksheet columns. The target
  `PCOS (Y/N)` is excluded from predictors, as are the two identifiers,
  marriage duration, pregnancy, abortion history, both β-hCG columns and
  the final unnamed column.
- The 45 classical bundles use 405 training records per fit. The six matched
  RBF SVM and six matched QSVC bundles use 96 per fit. Their test partitions
  contain 136 and 36 records respectively. Training values can differ across
  partitions. Only the two follicle counts have different observed extrema
  among the bundles using them here.
- Only the selected inputs of the current bundle belong in a request. The
  reliability demo accepts a fixed example ID and has no editable measurement
  fields. The research dashboards present saved aggregates. Neither adds
  predictors to the assessment.

## Reading the inventory

The first column gives the exact worksheet header and model key. When they
differ, quotation marks preserve the original edge space and an arrow points
to the canonical key. The label includes the required unit where applicable.
**N** is a numeric measurement, **I** a whole count, and **C** a numeric
category code with no physical unit. **Binary** always means 0 for No and 1
for Yes. The code list takes precedence over any numeric interval.

**Bounds** are inclusive saved extrema, followed by the number of models
in parentheses. **Null** gives the training-fitted imputation method.
**Median** and **mode** apply in every selecting model unless two methods
are listed. In that case, the order is classical / matched. Unknown values
are explicit nulls. Zero is an entered value. All inputs missing, incorrect
keys, non-finite values and invalid category codes fail validation. Cross-field
checks use only supplied measurements. Imputation can still produce
inconsistent combinations and does not establish missing clinical facts.

**Review** means clinical interpretation requires professional review. The
source keys indicate what guidance exists and where the evidence ends. A dash
in the consistency column means the application has no additional cross-field
test. The coding and arithmetic rules are software safeguards. No clinical
threshold was inferred from the table.

| Worksheet header → model key | Display label and unit | Type and encoding | Bounds (models) | Null | Validation and consistency | Guidance and clinical review |
|---|---|---|---|---|---|---|
| `" Age (yrs)"` → `Age (yrs)` | Age (years) | N, years | 20–48 (9) | Median | Positive. Helps scope resting vital signs guidance. | Yes. Study adults span a limited age range. Interpretation differs for adolescents and later reproductive stages [M, P]. |
| `Weight (Kg)` | Weight (kg) | N, kg | 31–108 (15) | Median | Positive. Check with height and BMI if all supplied. | Yes. Verify kg and the measurement context. No condition-specific weight cutoff [W, M]. |
| `Height(Cm)` | Height (cm) | N, cm | 137–180 (9) | Median | Positive. Convert cm to m in the BMI check. | Yes. Verify cm and technique [W, M]. |
| `BMI` | Body mass index (kg/m²) | N, kg/m² | 12.41788175–38.9 (12) | Median | Positive. Compare with weight ÷ height². | Yes. Arithmetic check only. Age and population matter for interpretation [M, P]. |
| `Cycle(R/I)` | Menstrual cycle regularity | C, 2 regular, 4 irregular | 2–4 (37) | Mode / median | Only 2 or 4. Do not derive this flag from cycle length. | Yes. The workbook omits exact cycle definitions and years since menarche [M, P]. |
| `Cycle length(days)` | Cycle length (days, workbook definition) | N, days | 0–12 (9) | Median | Nonnegative. Explain ambiguous definition and zero. | Yes. Confirm whether days represent bleeding or cycle interval. No guideline threshold can be mapped reliably [W, P]. |
| `Weight gain(Y/N)` | Weight gain | C, binary | 0–1 (43) | Mode / median | Binary. | Yes. No magnitude, timescale or cause is established [W]. |
| `hair growth(Y/N)` | Excess hair growth | C, binary | 0–1 (46) | Mode / median | Binary. | Yes. A binary entry does not capture scoring method, ethnicity or severity [W, P]. |
| `Skin darkening (Y/N)` | Skin darkening | C, binary | 0–1 (52) | Mode / median | Binary. | Yes. Site, timing and cause are unspecified [W]. |
| `Hair loss(Y/N)` | Hair loss | C, binary | 0–1 (9) | Mode | Binary. | Yes. Pattern, timescale and cause are unspecified [W, P]. |
| `Pimples(Y/N)` | Acne | C, binary | 0–1 (24) | Mode | Binary. | Yes. Severity, timing and other causes are unspecified [W, P]. |
| `Fast food (Y/N)` | Fast food consumption | C, binary | 0–1 (24) | Mode | Binary. | Yes. Frequency and portion definitions are unavailable [W]. |
| `Reg.Exercise(Y/N)` | Regular exercise | C, binary | 0–1 (9) | Mode | Binary. | Yes. Frequency, intensity and duration are unavailable [W]. |
| `Blood Group` | Blood group | C, 11 A+, 12 A−, 13 B+, 14 B−, 15 O+, 16 O−, 17 AB+, 18 AB− | 11–18 (6) | Mode | Choose an ABO/Rh category or Unknown. | Yes for source confirmation. Codes are documented. A blood group gives no measurement threshold for this assessment [W]. |
| `"Pulse rate(bpm) "` → `Pulse rate(bpm)` | Pulse rate (bpm) | N, bpm | 13–82 (6) | Median | Positive. Context advisory outside 60–100 for an adult at rest. | Yes. Rest, activity, fitness, medication and age affect interpretation. Sparse historical values and units require review [W, A]. |
| `RR (breaths/min)` | Respiratory rate (breaths/min) | N, breaths/min | 16–28 (6) | Median | Positive. Context advisory outside 12–18 for a healthy adult at rest. | Yes. Rest and measurement conditions are unknown. Pediatric interpretation differs [W, V]. |
| `Hb(g/dl)` | Hemoglobin (g/dL) | N, g/dL | 9–14.8 (6) | Median | Positive. Use the reporting lab’s units. | Yes. Sample and population reference intervals vary with context such as age and pregnancy [W, L]. |
| `Hip(inch)` | Hip circumference (inches) | N, inches | 26–48 (6) | Median | Positive. Same units as waist. Check supplied ratio. | Yes. Measurement landmarks and protocol are unavailable [W]. |
| `Waist(inch)` | Waist circumference (inches) | N, inches | 24–47 (9) | Median | Positive. Same units as hip. Check supplied ratio. | Yes. Measurement landmarks and applicable population guidance require review [W, P]. |
| `Waist:Hip Ratio` | Waist-to-hip ratio (unitless) | N, decimal ratio | 0.7619047619–0.9791666667 (6) | Median | Positive. Compare with waist ÷ hip. | Yes. Units must match. No clinical cutoff is applied [W, M]. |
| `FSH(mIU/mL)` | Follicle-stimulating hormone (FSH, mIU/mL) | N, mIU/mL | 0.21–5052 (6) | Median | Nonnegative. Check the ratio with LH. Flag recorded zero for review. | Yes. Match specimen, timing, assay and reference interval. Verify very large historical values with the source [W, L]. |
| `LH(mIU/mL)` | Luteinizing hormone (LH, mIU/mL) | N, mIU/mL | 0.1–14.69 (6) | Median | Nonnegative. Zero cannot support a supplied FSH/LH ratio. | Yes. Match specimen, cycle phase and assay [W, L]. |
| `FSH/LH` | FSH/LH ratio (unitless) | N, decimal ratio | 0.2282608696–1372.826087 (6) | Median | Nonnegative. Compare with FSH ÷ LH. | Yes. Arithmetic agreement cannot establish assay validity or diagnosis [W, L]. |
| `TSH (mIU/L)` | Thyroid-stimulating hormone (TSH, mIU/L) | N, mIU/L | 0.22–65 (6) | Median | Nonnegative. Flag recorded zero for review. | Yes. Lab method, age and pregnancy status affect interpretation [W, L]. |
| `AMH(ng/mL)` | Anti-Müllerian hormone (ng/mL) | N, ng/mL | 0.1–66 (3) | Median | Nonnegative. Flag recorded zero for review. Diagnostic-assisted only. | Yes. Assay, age and clinical context matter. AMH alone cannot establish PMOS [W, L, P]. |
| `PRL(ng/mL)` | Prolactin (PRL, ng/mL) | N, ng/mL | 0.4–111.74 (6) | Median | Nonnegative. Flag recorded zero for review. | Yes. Collection conditions, medications and method affect the result [W, L]. |
| `Vit D3 (ng/mL)` | Vitamin D3 (ng/mL) | N, ng/mL | 6.077–5418.6 (6) | Median | Nonnegative. Flag recorded zero for review. | Yes. Confirm exact metabolite, method and units. The largest historical values require source verification [W, L]. |
| `PRG(ng/mL)` | PRG (ng/mL) | N, ng/mL | 0.1–25.3 (6) | Median | Nonnegative. Flag recorded zero for review. | Yes. The workbook does not expand PRG. Confirm analyte, assay and collection timing before interpretation [W, L]. |
| `RBS(mg/dl)` | Random blood glucose (mg/dL) | N, mg/dL | 60–225 (6) | Median | Positive. Record the random measurement in mg/dL. | Yes. Fasting thresholds are inapplicable to this field. Timing and specimen context matter [W, L]. |
| `BP _Systolic (mmHg)` | Systolic blood pressure (mmHg) | N, mmHg | 12–140 (6) | Median | Positive and greater than paired diastolic reading. | Yes. Verify technique, cuff, units and implausibly low historical readings with the source [W, V]. |
| `BP _Diastolic (mmHg)` | Diastolic blood pressure (mmHg) | N, mmHg | 8–100 (6) | Median | Positive and less than paired systolic reading. | Yes. Both readings should come from the same measurement. No pressure category is assigned [W, V]. |
| `Follicle No. (L)` | Left ovary follicle count (count) | I, follicles | 0–22 (15 classical), 0–16 (4 matched) | Median | Nonnegative integer. Zero with positive same-side average size needs context. | Yes. Technique, definition and age affect counts. A count alone cannot establish PMOS [W, P]. |
| `Follicle No. (R)` | Right ovary follicle count (count) | I, follicles | 0–20 (15 classical), 0–18 (4 matched) | Median | Nonnegative integer. Zero with positive same-side average size needs context. | Yes. Confirm side, protocol and denominators [W, P]. |
| `Avg. F size (L) (mm)` | Average left follicle size (mm) | N, mm | 0–24 (3) | Median | Nonnegative. Review zero and a positive value with zero left count. | Yes. Protocol and included follicles are unspecified [W, P]. |
| `Avg. F size (R) (mm)` | Average right follicle size (mm) | N, mm | 0–24 (3) | Median | Nonnegative. Review zero and a positive value with zero right count. | Yes. Protocol and included follicles are unspecified [W, P]. |
| `Endometrium (mm)` | Endometrial thickness (mm) | N, mm | 0–18 (3) | Median | Nonnegative. Flag recorded zero for review. | Yes. Scan method, cycle phase and clinical context matter [W, P]. |

## Arithmetic and quality checks

- **BMI** uses kg divided by the square of height in metres. **Waist-to-hip
  ratio** uses waist divided by hip with both entered in inches. **FSH/LH**
  uses FSH divided by LH in matching units. A zero denominator cannot define a
  ratio. A ratio can be checked only against its own measurements.
- Absolute differences of up to 0.05 kg/m² for BMI and 0.005 for the two
  ratios allow rounding to one and two decimal places respectively. These
  tolerances are implementation choices. They do not measure clinical
  agreement, uncertainty in the component readings or permissible assay error.
- The blood pressure pair must describe the same measurement. The systolic
  reading must exceed the diastolic reading. This ordering rule cannot
  identify the correct units or establish hypertension.

Applying those arithmetic checks to the cleaned workbook for audit purposes
found 7 BMI discrepancies, 2 FSH/LH discrepancies, no waist-to-hip discrepancies
and 1 blood pressure ordering conflict. A zero count coincided with a positive
mean size for the same ovary in 3 left and 10 right records. Check how the
source defined the size denominator before interpreting these combinations.
The recorded minima for blood pressure and maxima for FSH and vitamin D also
merit source verification. The audit made no corrections to the workbook,
saved models or research scores.

After cleaning, cycle regularity, fast food consumption and AMH each contain
one missing value. The source issues were an unsupported cycle code, a blank
response and a nonnumeric AMH cell, respectively. There was also a zero
cycle-length entry. The historical loader and trained imputers retain their
original behavior. A new user-entered invalid code must be corrected rather
than silently reclassified as missing.

## Guidance and limitations

**Verified locally.** [W] means the workbook itself. The `Instructions` sheet
specifies source units (row 3), Yes and No (row 6), blood groups (rows 7–14),
separate pressure fields (row 15) and random glucose (row 18). [M] means
the existing software and model contract. See the [allowlist and loader](../pcos/data.py),
[fitted preprocessing](../pcos/models.py), [training bounds](../pcos/train.py),
[display metadata](../pcos/input_fields.py) and [benchmark notes](results.md).
The cycle mapping in the UI is an existing project convention. It is absent
from the workbook's instruction sheet.

**External guidance for review.** The workspace blocked direct retrieval of
the clinical sources. The links below identify relevant published guidance
and its intended scope. Their current wording was not independently checked
in this environment. Confirm it with a clinical reviewer before any use
beyond the fictional demonstration.

- [A] [American Heart Association, All About Heart Rate (Pulse)](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse).
  The comparison of 60–100 bpm is for adults at rest. A lower rate may occur
  with athletic conditioning or medicines. The form does not establish
  activity, sleep, medication or a person's baseline.
- [V] [MedlinePlus, Vital signs](https://medlineplus.gov/ency/article/002341.htm).
  The breathing comparison of 12–18 breaths/min applies to an average
  healthy adult at rest. Reference intervals can vary. Neither resting
  comparison should be applied as a pediatric, exercise or emergency rule.
  The project assigns no clinical category to a single pressure pair.
- [L] [MedlinePlus, How to Understand Your Lab Results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/).
  Use the reporting laboratory's method, units and population-specific
  interval for interpretation. The workbook lacks the assay manufacturer,
  calibration, sample timing, limits of detection and applicable reference
  intervals. No assay-specific cutoffs are available for this demonstrator.
- [P] [2023 international evidence-based PCOS guideline](https://doi.org/10.1210/clinem/dgad463),
  also cited in the [research methodology](research.md). Age and reproductive
  stage matter. The guideline distinguishes adult and adolescent evaluation.
  Ultrasound and AMH require clinical context. AMH alone cannot diagnose the
  condition. The historical workbook features cannot establish that current
  guideline definitions or measurement protocols were followed.

## Questions for the study team and clinical reviewer

1. Can the data owner verify cycle codes, whether cycle length means time
   between periods or bleeding duration, and which zero entries denote missing
   observations? Which symptom questions and time windows were used?
2. Were vital signs collected at rest, and do the low pulse and pressure
   entries reflect the intended units? Can the team confirm how to handle
   observations that fall in sparsely represented parts of a training range?
3. Can the laboratory supply analyte definitions, especially PRG and vitamin D,
   assay/platform details, specimen conditions, relevant cycle timing and
   age-specific reference intervals? How were values below detection recorded?
4. Which imaging protocol defined follicle counts, mean sizes and endometrial
   thickness? How should a positive average with zero follicles be represented?
5. Do the rounding rules match original measurement precision? What minimum
   set of observed inputs would be adequate for a future validated use case?
   The current software permits partial fictional records with disclosures.
