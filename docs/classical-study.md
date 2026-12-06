# Classical PCOS optimization study

## Protocol fixed before evaluation

This study uses the same authorized 541-record Kottarathil workbook as the
original project, with 177 positive and 364 negative labels. It compares
13 symptom and demographic inputs separately from 36 diagnostic-assisted
inputs. The latter include AMH and ultrasound, which can overlap with
criteria for assigning PCOS labels. Performance in that scenario describes
classification with those measurements available.

The existing loader enforces feature allowlists and removes patient and row
identifiers. The preflight found no repeated identifiers, duplicate records,
identical feature pairs, direct target copies, or deterministic encodings
among low-cardinality features. That audit checks for obvious leakage.
It cannot establish when features were measured relative to diagnosis.

All model families share five shuffled stratified outer folds with seed 42.
The same three stratified inner folds within each outer training partition
choose settings using mean balanced accuracy. Ties keep the first
predefined grid entry. The study compares no selection with eight-field
ANOVA, mutual information, logistic-regression RFE, and Extra Trees
importance ranking. Categorical fields use mode imputation and numeric
fields use median imputation. The predictive pipeline then scales numeric
fields and one-hot encodes categories. For feature ranking only,
ANOVA, RFE, and Extra Trees see numeric category codes. Mutual information
treats those fields as discrete. All fitted steps use only their respective
training rows. The protocol uses no resampling and retains default class
thresholds. Logistic regression, RBF SVM, and random forest use balanced
class weights. The other estimators retain their default weighting.

| Model family | Inner search beyond feature selection |
|---|---|
| Logistic regression | C of 0.1, 1, or 10 |
| RBF SVM | C of 1 or 10 and gamma of scale or 0.02 |
| Random forest | Depth of 5 or unlimited and minimum leaf size of 1 or 4 |
| XGBoost | Depth of 2 or 4 and learning rate of 0.05 or 0.12 |
| CatBoost | Depth of 3 or 5 and learning rate of 0.04 or 0.12 |
| LightGBM | 7 or 15 leaves and learning rate of 0.04 or 0.12 |
| Soft voting | Equal weights or double weight on LightGBM |
| Stacking | Logistic meta-model C of 0.1, 1, or 10 |

Both ensembles use logistic regression, random forest and LightGBM base
learners with fixed settings and the selected feature method. Each member
owns its preprocessing pipeline. Stacking fits the meta-model on predictions
from three internal stratified folds, whose base pipelines each fit their
own imputation and feature selection. This prevents the held-out stacking
rows from contributing to the preprocessing used to predict them.

Outer score means and sample standard deviations summarize fold variability.
The folds share training rows, so the reported deviations are descriptive.
Pooled confusion matrices count each outer validation record once per method.
Prediction time is the wall time for a batch of about 108 records. Refit time
and full search time are recorded separately. Timings depend on the machine
and concurrent workers.

Each outer fold also evaluates a single **inner-selected family**, chosen by
inner balanced accuracy from the eight tuned families. This estimates the
whole selection procedure. The final demonstration configuration is chosen by
repeating the same training-only search across the full data for each scenario
and refitting its winner. Its inner CV score is a tuning score. The
outer score for the selection procedure is the relevant performance estimate.
Permutation importance is computed on outer validation records for that
fold's selected family and averaged across folds. It measures changes in
balanced accuracy, and a zero or negative value can reflect redundancy or
sampling variation. It does not show medical causation.

## Reproduce on Windows

From the project root with the authorized workbook in `data`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-classical.txt
.\.venv\Scripts\python.exe -m pcos.classical_study --data data\PCOS_data_without_infertility.xlsx --sheet Full_new --output runs\pcos_classical_study
.\.venv\Scripts\python.exe -m pytest -q
```

Use a new output directory for a rerun. Optional `--jobs 2` or `--jobs 4`
runs independent outer folds concurrently. The output contains the JSON
report, two trusted local demo bundles and six figures. The Web and
Streamlit applications still use their existing reports and saved models.

## Reading historical and published accuracy

The historical 91.2% was ordinary accuracy on one 136-record diagnostic-assisted
holdout. Both eight-feature logistic regression and eight-feature SVM reached
that value. The new study reports means across five outer folds with inner
selection by balanced accuracy. The two protocols use different held-out
rows and selection procedures, so the new mean cannot establish a gain or
loss against the old holdout by itself. [Original results](results.md#diagnostic-assisted--classical-benchmarks)

Reported values of 92.64%, 96.33%, and 96.58% supplied in the project brief are
context. The exact papers, splits, and preprocessing were not verified for
this run. Two studies on the same source can differ because of record
filtering, diagnostic measurements available to the model, which rows were
held out, metric definitions, threshold choices, or selection and resampling
procedures. A single split can also differ from a nested-CV mean by chance.
These are possible explanations. The available evidence does not establish
which applies to the 96.58% result. A fair replication would need that study's
exact cohort, features and evaluation protocol.
[Source workbook](https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos) · [Nested CV methodology](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html)
