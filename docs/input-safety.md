# Fictional assessment input validation

Qureva AI is a research prototype. Use fictional measurements only. The
classifiers learned historical PCOS labels from a previously studied workbook.
A saved model output supplies neither a diagnosis nor a personal probability.
The [field audit](input-field-audit.md) lists all 36 input columns, units, codes,
imputers, observed training bounds and open questions for clinical review.

## Checks before inference

| Check | What Qureva does |
|---|---|
| Invalid input | Blocks non-finite numbers, text, invalid codes, fractional follicle counts and impossible signs or zeros for measurements such as height. |
| Conflicting measurements | Blocks disagreements among fully supplied inputs. Checks the pressure pair, BMI, the waist-to-hip ratio and the FSH/LH ratio. |
| Outside training range | Blocks a value outside the selected artifact’s saved minimum and maximum. This conservative project policy applies even just outside either edge. |
| Missing model bounds | Blocks a supplied measurement when the selected bundle lacks usable observed bounds for it. |
| Unusual measurement | Gives nonblocking context for adult resting pulse and breathing rate. These comparisons are educational. |
| Clinical interpretation unavailable | Explains uncertainty about units, populations, assays, measurement conditions, cycle-length wording and scan methods. Gives no universal lab or imaging cutoffs. |
| Missing information | Discloses the fields that would use the saved training-fitted imputer. Blocks an entirely blank assessment. |

The validator reads only the selected model’s fields. The physical and
arithmetic rules operate on entered measurements. BMI uses kg and m squared.
Waist and hip use matching units. FSH and LH must use matching units and
refer to the same sample. The consistency tolerances are 0.05 for BMI and
0.005 for the ratios to allow rounding. These software choices still require
review against the original measurements and their precision.

The model bounds answer whether a value falls between two saved training
extrema. This screen cannot assess sample density, multivariate support,
diagnostic validity or missing-data uncertainty. An in-range record can still
fall in a sparsely represented region. The project applies no automatic unit
conversion, value correction or substitution for a supplied value. Explicit
unknowns use the imputer already fitted in the selected model. Accepted inputs
follow the original preprocessing and inference path.

## Reference scope

- Adult resting pulse education uses 60–100 bpm. Fitness, medication, activity
  and the circumstances of measurement affect interpretation.
  [American Heart Association](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse)
- Resting breathing education uses the 12–18 breaths/min example for an
  average healthy adult. When a supplied age is under 18, the form suppresses
  the adult comparisons and flags the need for age-specific context.
  [MedlinePlus vital signs](https://medlineplus.gov/ency/article/002341.htm)
- A lab result needs the applicable assay, units, timing and reporting
  laboratory’s interval. The workbook defines RBS as random glucose and
  omits the exact PRG analyte and vitamin D assay.
  [MedlinePlus lab results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/)
- Ultrasound and AMH require age and method context. The guideline
  distinguishes adult and adolescent evaluation. The demo supplies no
  diagnostic criteria or numerical interpretation of these measurements.
  [International evidence-based PCOS guideline](https://doi.org/10.1210/clinem/dgad463)

The workspace blocked direct retrieval of the clinical pages. The workbook
definitions and saved bounds were verified locally. The source links and
educational comparisons still need direct review by the study team. See
the [clinical review questions](input-field-audit.md#questions-for-the-study-team-and-clinical-reviewer).

## FastAPI contract

1. Get the exact schema from `GET /api/models/{model_id}/features`. Each
   feature includes its original key, label, unit, guidance, type, category
   choices and available observed bounds.
2. Send `POST /api/models/{model_id}/validate` with
   `{"inputs": {"<saved key>": 26, "<other saved key>": null}}` for a preview.
   Supply all and only the selected model’s keys. Use finite JSON numbers
   for known values and explicit nulls for unknowns. The endpoint returns
   HTTP 200 with the checks and performs no inference.
3. Send the same body to `POST /api/models/{model_id}/predict`. Before
   calling the model, the server computes the checks again. On success the
   response includes the existing class and imputed-field information plus
   the checks applied to that exact input. The existing
   `outside_observed_range` field stays empty for successful predictions.
   Unsupported values now return HTTP 422 with `detail` and `validation`.

The `validation` object has `version`, `can_predict` and `issues`. Each issue
has `kind`, a stable `code`, affected `fields` using the original keys,
a `message`, a `blocking` flag and either a `reference` with title, URL and
context or null. The current version is `qureva-input-v1`. Requests with
malformed bodies return HTTP 422 with this same structure. The validation
error response omits the submitted values and arbitrary keys. Validation
and successful inference responses use `Cache-Control: no-store`. The
backend does not put these measurements in the account database or research
reports.

## Demonstrate the checks

1. Launch the [web application](qureva-web.md#exact-windows-commands) and open
   **PMOS assessment** as a guest. Select the clinical **Logistic Regression**
   model with 30 inputs. Enter fictional age 26 and choose **Next**.
2. Enter 45 bpm as the pulse. The adult resting comparison appears beside the
   field and cites the AHA. You can carry the warning into review, analysis
   and results because 45 is inside the saved extrema.
3. Return to the measurements and try 60 bpm. It is at the lower boundary
   of the adult resting comparison and inside the model’s extrema, so the
   pulse advisory clears.
4. Try 100 bpm. It is at the upper boundary of the adult comparison and above
   the model’s 82 bpm maximum. The form explains the model limit, returns
   focus to the pulse on **Next** and withholds classification.
5. Try fictional weight 64 kg, height 162 cm and BMI 29. The BMI conflict
   clears when you enter a consistent rounded value such as 24.4. Any
   unknowns are listed in review along with the imputation disclosure.

For a project discussion, use the three pulse examples to explain the separate
questions. Can the form read the input and reconcile it with the other entries?
Does an adult resting reference apply? Does the selected model have observed
bounds that contain the value? A model score from historical data cannot
answer whether a measurement is safe or whether a person has PMOS.
