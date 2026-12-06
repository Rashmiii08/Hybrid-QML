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

## Verified results

### Symptom-only

Outer-fold means. Accuracy and balanced accuracy include sample fold SD in percentage points. Fit and batch prediction times are in seconds.

| Family | Accuracy ± SD | Balanced accuracy ± SD | Sensitivity | Specificity | Precision | F1 | ROC AUC | Fit (s) | Predict (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 83.36% ± 2.72 | 82.85% ± 2.50 | 81.35% | 84.35% | 71.90% | 0.762 | 0.879 | 0.0606 | 0.0087 |
| RBF SVM | 83.18% ± 1.50 | 82.58% ± 1.50 | 80.81% | 84.35% | 71.65% | 0.759 | 0.884 | 0.0603 | 0.0107 |
| Random Forest | 84.29% ± 3.65 | 82.52% ± 3.36 | 77.41% | 87.64% | 75.65% | 0.764 | 0.881 | 0.2948 | 0.0143 |
| XGBoost | 82.44% ± 2.85 | 78.85% ± 2.77 | 68.41% | 89.28% | 76.10% | 0.719 | 0.869 | 0.0696 | 0.0108 |
| CatBoost | 82.80% ± 3.87 | 79.12% ± 3.99 | 68.40% | 89.84% | 77.14% | 0.723 | 0.876 | 0.1307 | 0.0108 |
| LightGBM | 82.07% ± 3.33 | 77.40% ± 4.49 | 63.87% | 90.94% | 77.46% | 0.698 | 0.864 | 0.0798 | 0.0100 |
| Soft voting | 83.73% ± 3.85 | 80.97% ± 4.00 | 72.94% | 89.00% | 76.59% | 0.747 | 0.882 | 0.3514 | 0.0365 |
| Stacking | 83.55% ± 4.52 | 80.96% ± 5.08 | 73.46% | 88.46% | 75.74% | 0.745 | 0.873 | 1.2675 | 0.0337 |
| Inner-selected family | 83.36% ± 2.56 | 82.26% ± 2.96 | 79.08% | 85.44% | 72.65% | 0.757 | 0.879 | 0.2083 | 0.0118 |

### Diagnostic-assisted

Outer-fold means. Accuracy and balanced accuracy include sample fold SD in percentage points. Fit and batch prediction times are in seconds.

| Family | Accuracy ± SD | Balanced accuracy ± SD | Sensitivity | Specificity | Precision | F1 | ROC AUC | Fit (s) | Predict (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 89.46% ± 2.14 | 89.28% ± 2.11 | 88.73% | 89.84% | 81.09% | 0.847 | 0.954 | 0.0690 | 0.0092 |
| RBF SVM | 89.46% ± 2.43 | 89.27% ± 2.72 | 88.70% | 89.84% | 80.99% | 0.846 | 0.959 | 0.0497 | 0.0100 |
| Random Forest | 88.16% ± 2.83 | 87.14% ± 3.32 | 84.17% | 90.11% | 80.71% | 0.823 | 0.955 | 0.1881 | 0.0150 |
| XGBoost | 91.13% ± 1.69 | 88.77% ± 2.62 | 81.94% | 95.61% | 90.18% | 0.857 | 0.955 | 0.0729 | 0.0130 |
| CatBoost | 89.46% ± 1.56 | 87.39% ± 2.55 | 81.37% | 93.41% | 85.73% | 0.834 | 0.956 | 0.0978 | 0.0144 |
| LightGBM | 90.21% ± 2.10 | 88.09% ± 2.84 | 81.94% | 94.24% | 87.43% | 0.845 | 0.958 | 0.0833 | 0.0095 |
| Soft voting | 90.94% ± 1.23 | 89.21% ± 1.63 | 84.19% | 94.23% | 87.67% | 0.859 | 0.955 | 0.4133 | 0.0357 |
| Stacking | 91.12% ± 1.82 | 89.49% ± 2.18 | 84.75% | 94.23% | 87.78% | 0.862 | 0.957 | 1.5045 | 0.0327 |
| Inner-selected family | 90.38% ± 2.52 | 89.81% ± 2.37 | 88.14% | 91.48% | 83.71% | 0.858 | 0.956 | 0.6414 | 0.0182 |

## Interpretation and demo recommendation

Diagnostic-assisted XGBoost had the highest mean ordinary accuracy at
**91.13%**. Stacking was close at **91.12%** and had the best mean balanced
accuracy among the eight fixed families at **89.49%**. XGBoost's higher
specificity came with lower sensitivity than stacking or RBF SVM. In the
symptom-only scenario, random forest had the highest ordinary accuracy
(**84.29%**) and logistic regression the highest balanced accuracy
(**82.85%**). These comparisons are descriptive across the tested families.

The highest single-fold ordinary accuracy was **93.58%** in the
diagnostic-assisted scenario and **90.74%** for symptoms. No mean or
individual fold reached 94–96% in this protocol. The results leave open
whether a different, independently tested approach could reach that range.
Diagnostic-assisted XGBoost and stacking were close to the historical
91.2% holdout numerically. The differing evaluations cannot establish
that either approach improved on it.

For the fictional symptom-based demonstration, use the refitted eight-field
**RBF SVM with mutual-information selection**, C = 10 and gamma = 0.02.
The training-only follow-up selected this setting on all 541 records.
The matched selection-procedure estimate was **83.36% ordinary accuracy**
and **82.26% balanced accuracy** in the outer folds. These scores summarize
the procedure that sometimes selected other families. The fixed RBF SVM
family averaged **83.18% accuracy** and **82.58% balanced accuracy**.
Neither estimate is a new independent test of the full-data refit.

For a separate diagnostic-assisted comparison, the training-only procedure
selected **RBF SVM with eight ANOVA-selected fields**, C = 1 and gamma =
0.02. Its selected fields included both follicle counts. The saved
diagnostic-assisted model illustrates how results change when measurements
that overlap with diagnostic criteria are available. It is less suitable
for a demo about symptom-only inputs.

Outer-fold permutation importance for the inner-selected symptom models
was highest for excess hair growth and skin darkening, each about a
4.3-point mean change in balanced accuracy after shuffling. Right follicle
count dominated the diagnostic-assisted analysis at about 12.4 points.
These scores summarize model behavior and can vary across correlated inputs.

The completed run took about 10 minutes with four workers in Linux. The
first attempt hit LightGBM's restrictions on punctuation in feature names.
The completed run used stable internal names for encoded columns and
preserved the original report labels. Both saved demonstration bundles
loaded in a fresh Python process and accepted fictional inputs.
