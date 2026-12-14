# Qureva AI CSE Mini-Project demonstration

Introduce the case study as **PMOS (formerly PCOS)**, expanded as
**Polyendocrine Metabolic Ovarian Syndrome**. The original PCOS dataset and
saved model class labels retain their historical name. This demo classifies
historical labels using saved models and has no validated clinical use.
[Terminology and research provenance](../README.md#terminology-and-research-provenance)

## Prepare the laptop

Use Python 3.12 and the dependencies pinned in [requirements.txt](../requirements.txt).
Copy the trusted saved artifacts to these paths under the project root:

| Path | Contents |
|---|---|
| `runs/pcos/` | Original `report.json` and all 57 `.joblib` models |
| `runs/pcos_qsvc_study/report.json` | Earlier matched QSVC learning curves |
| `runs/pcos_qamo_fs/report.json` | Initial 240-record QAMO-FS study |
| `runs/pcos_qamo_repeated_cv/report.json` | Final 541-record controlled follow-up |

These files are kept outside Git. Use your trusted backup or privately transfer
them from the existing cloud workspace. Only open Joblib files from your own
trusted run. The earlier original-run ZIP contains the first row of the table
only. Keep the workbook and artifacts out of a public repository.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8581
```

Open [http://localhost:8581](http://localhost:8581). Restore missing files
before the presentation. The original run supplies inference, while the later
reports supply the research charts. The dashboard does not train at startup.

## Walk through the six pages

1. **Overview.** Introduce Qureva AI as a CSE Mini-Project for PMOS (formerly
   PCOS) research using the original PCOS dataset. Show the 541 records and
   the three full-workbook results.
2. **Dataset Explorer.** Show class counts, missing values and the correlation
   view. Explain that identifiers are excluded and AMH and ultrasound are
   reserved for diagnostic-assisted experiments.
3. **PMOS Prediction.** Select a symptom-based logistic regression experiment.
   Tick **Fill a fictional symptom example**, submit, and show the selected
   experiment's held-out metrics. Switch to a symptom QSVC experiment and
   repeat with the fictional example. A blank input uses training-fitted
   imputation. The output is a model class, never a medical conclusion.
4. **Model Comparison.** Select the matched quantum subset to show shared
   features and evaluation rows. Keep the diagnostic-assisted full holdout
   separate when explaining scores.
5. **Explainable AI.** Show which inputs caused the largest decrease in model
   performance when shuffled. This measures model behavior across a dataset.
   It does not explain one individual's result or establish a medical cause.
6. **Research Insights.** Start with the full-workbook follow-up and open the
   per-fold table. Point out the large loss on fold 3 and the higher search
   cost. The exploratory learning curves and initial Pareto study appear
   below for context.

Before presenting, check the projector and text size, try both fictional
predictions, and confirm all four reports load. Use the documented values if a
report is unavailable during the presentation. [Verified full-workbook results](qamo-repeated-cv.md#verified-full-workbook-results)

## Explain the system

The loader reads the authorized `Full_new` worksheet and validates the
binary target, drops identifiers and duplicate records, and applies explicit
feature allowlists. The cleaned workbook has 541 records, including 177
positive and 364 negative records. Model training fits imputation, scaling
and feature selection on training folds. Balanced class weights give each
class comparable influence. Final models are stored separately from reports.
The dashboard reads the reports and applies saved preprocessing at prediction
time. [Architecture and preprocessing](research.md#architecture)

Logistic regression fits a linear classifier. RBF SVM uses a nonlinear
similarity function. Random forest votes across decision trees. QSVC uses
a quantum circuit to encode inputs and Qiskit to simulate how similar the
resulting states are. A classical SVM optimizer uses that fidelity kernel.
QAMO-FS searches a bounded set of feature and circuit configurations using
validation performance, sensitivity, feature stability, and resource cost.
The final study compared two inner validation protocols on shared outer folds.
[QAMO-FS method](qamo-fs.md#design) · [Controlled follow-up](qamo-repeated-cv.md#protocol)

The contribution is a reproducible comparison of performance and resource
trade-offs. Repeated-inner QAMO-FS averaged 81.17% balanced accuracy versus
80.77% for the original adaptive protocol and 81.69% for four-feature ANOVA
QSVC. The +0.40-point change came with mixed folds and longer search. These
exploratory results come from a single previously studied workbook. They
provide no evidence of prospective screening benefit, clinical readiness,
or quantum hardware acceleration.

## Beginner viva questions

| Question | Short answer |
|---|---|
| What did the project predict? | Recorded PCOS labels from an existing workbook. It was a retrospective classification study. |
| Why use balanced accuracy? | It averages sensitivity and specificity, so both classes count equally despite different class sizes. |
| What does the quantum model do? | The simulator encodes features into states and computes how similar those states are. A classical SVM uses the similarities. |
| What does one more feature cost? | This encoding uses one qubit per feature. Simulated state size grows as powers of two, so the extra qubit increases memory and computation. |
| What does a Pareto frontier show? | Candidates where you cannot improve an objective without giving up something on another objective. |
| Why are there inner and outer folds? | The inner folds choose settings. The outer folds estimate how those settings perform on records that were left out of that selection. |
| Did QAMO-FS beat ANOVA? | No. The repeated variant reached 81.17% mean balanced accuracy, while four-feature ANOVA reached 81.69%. |
| Why use fictional examples? | They demonstrate the interface and avoid exposing anyone's medical information. |
