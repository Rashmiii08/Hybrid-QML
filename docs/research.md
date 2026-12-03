# PCOS research methodology

## Research question and contribution

Can a small clinical feature budget retain competitive held-out PCOS classification performance while balancing sensitivity, specificity, interpretability, and compute cost? The contribution is a reproducible comparison with explicit feature budgets and matched cohorts. Screening and bedside clinical utility would require prospective validation.

Feature selection, permutation importance, and quantum kernels are established techniques. Existing work motivates treating this as a benchmark design contribution. Before making stronger novelty claims, perform a literature search for reduced-feature PCOS studies, feature availability or cost, explainable ML, quantum feature selection, fidelity kernels, and classical–quantum fusion. The three feature-availability scenarios distinguish symptom and demographic inputs, clinical and laboratory inputs, and diagnostic-assisted classification.

References for the design and its limits:

- Kottarathil's dataset page identifies the source and provides acquisition and usage details. [Kaggle dataset](https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos)
- The 2023 international PCOS guideline describes diagnostic criteria and the role of ultrasound and anti-Müllerian hormone. [Guideline](https://doi.org/10.1210/clinem/dgad463)
- Havlíček et al. describe quantum feature spaces and kernel classification. [Nature](https://doi.org/10.1038/s41586-019-0980-2)
- Qiskit documents the implementation used here. [FidelityStatevectorKernel](https://qiskit-community.github.io/qiskit-machine-learning/stubs/qiskit_machine_learning.kernels.FidelityStatevectorKernel.html)

## Architecture

```mermaid
flowchart TD
    A[PCOS workbook or CSV] --> B[Schema checks and descriptive audit]
    B --> C[Stratified 75/25 split]
    C --> D[Training cohorts and cross-validation folds]
    D --> E[Fold-fitted imputation and feature ranking]
    E --> F[Classical preprocessing and models]
    E --> G[Angle scaling]
    G --> H[ZZ feature map and statevector fidelity kernel]
    G --> I[Matched classical RBF kernel]
    H --> J[QSVC]
    F --> K[Held-out evaluation]
    I --> K
    J --> K
    K --> L[Permutation importance and saved artifacts]
    L --> M[Streamlit research dashboard]
```

## Experiment protocol

1. Normalize case and whitespace in recognized source names. Keep a declared feature allowlist. Exclude row numbers, patient file numbers, free-form fields, and pregnancy-related inputs. Reject repeated patient identifiers or conflicting duplicate feature rows for manual review. Drop exact duplicate feature and label rows after recording their count. Values that cannot be parsed and out-of-code categories become missing. IQR outlier flags are descriptive so anomalous values remain inspectable.
2. Compare symptom and demographic inputs with clinical and laboratory inputs that exclude AMH and ultrasound. Evaluate AMH and ultrasound only in the diagnostic-assisted scenario because those measurements overlap diagnostic criteria. Interpret that scenario as classification with richer measurements.
3. Make a stratified 75/25 split with seed 42. Use up to three stratified folds inside training. Train-only feature ranking uses median imputation and a univariate ANOVA F score on source fields. A high score reflects separation between classes and can favor correlated inputs. The classical models impute numeric fields and scale them, while coded categories use mode imputation and one-hot encoding. The matched comparison uses numeric category codes and clipped 0–π angle scaling in both models. Ordinal treatment of codes is a limitation. Explicit feature budgets preserve original field names and avoid extra PCA components.
4. Compare logistic regression, RBF SVM, and random forest on full and feasible reduced features. Logistic regression fits a linear decision rule. The RBF SVM finds a separating rule using similarities. Random forest combines predictions from many sampled decision trees. Use balanced class weights and a small hyperparameter grid, selecting by mean cross-validation balanced accuracy. Final test data is held out until evaluation.
5. Compare exact-statevector QSVC and RBF SVM using identical stratified train/test subsets, features, folds, and scaling. Default caps are 96 train and 36 test. Two- and four-input runs use one qubit per source field and one layer of linear ZZ entanglement. The quantum kernel evaluates squared state overlaps. QSVC learns a support-vector decision rule using those similarities. Exact simulation avoids finite-shot noise. Near-term hardware would require a separately validated sampling or fidelity implementation.
6. Measure model refit, hyperparameter search and batch prediction time separately. Pairwise kernel matrices have up to train² and train × test entries and simulated state size grows as 2^qubits. Report times with the recorded Python, platform, processor architecture, and package versions. No optional kernel fusion is included.

## Reading the outputs

- **Accuracy** is the fraction of correctly classified examples.
- **Sensitivity** measures correctly classified positives, and **specificity** measures correctly classified negatives.
- **Precision** measures how many predicted positives are positive. **F1** is the harmonic mean of precision and sensitivity.
- **Balanced accuracy** averages sensitivity and specificity. **ROC AUC** measures ranking performance across thresholds.
- **Confusion matrix** rows are observed classes and columns are predicted classes. Counts are ordered as true negatives, false positives, false negatives, and true positives.
- **Permutation importance** measures the held-out balanced-accuracy decrease after shuffling an input three times. Correlation can distribute importance across fields. Small cohorts yield noisy importances, which describe model behavior and do not establish medical causation.

Use the report hash to identify the exact dataset release and use matched-group rows for direct comparisons. Test scores across different cohorts answer different questions. The supplied workbook was evaluated locally. See [real-data results](results.md) for the workbook audit and held-out metrics. Report incomplete quantum runs and retain the full result distributions rather than choosing feature budgets using test scores.

Potential follow-up work includes verifying feature coding against source documentation, preregistering primary comparisons, running repeated splits with uncertainty intervals, testing on external data, evaluating prospective screening cohorts, and benchmarking a shot-based kernel.

## Faculty viva

**What is hybrid about the model?** A quantum circuit defines similarity, and a classical support-vector optimizer learns the decision rule.

**Why keep features small?** Each original field needs a qubit. Simulation cost grows with qubits and pairwise kernel evaluations.

**How do you avoid leakage?** The final test set is held out first. Selector, imputer, scaler, and parameter search fit within training folds.

**Why compare with RBF?** Both models use the same records, fields, scaled inputs, and training folds. This makes the kernels the main intended difference.

**What does a high follicle importance mean?** The fitted model relies on follicle measurements for this cohort. Those measurements overlap with diagnostic criteria, so the result does not demonstrate prospective screening.

**What would justify a quantum advantage claim?** A reproducible benefit against appropriately tuned classical baselines at equivalent data budgets, with uncertainty and computational trade-offs reported. Exact simulation on a small dataset alone cannot demonstrate a hardware advantage.

## Exploratory symptom-only QSVC study

Run this study separately from the original benchmark. It uses the same loader and
seed-42 stratified split. On the project workbook that gives 405 training and 136
test records. The study draws nested stratified cohorts of 96, 160 and 240 from the
training partition, largest to smallest. The ordered test rows stay fixed across
all cohorts, feature budgets and models. The report records hashes of ordered row
positions and the workbook file hash so these choices can be reproduced without
exporting individual predictions or identifiers.

For each cohort and budget, the study uses two repeats of three stratified folds.
The feature selector, imputer and angle scaler are fitted separately inside each
fold. The grid compares ANOVA and mutual information, one and two ZZ repetitions,
and linear and full entanglement for four qubits. With two qubits the two
entanglement names give the same single edge, so only linear is evaluated. QSVC
tunes C over 0.1, 1 and 10. Its fold fidelity matrix is reused across C values.
The final quantum model is Qiskit's QSVC. The classical RBF SVM searches those C
values and gamma values of `scale`, 0.01, 0.1 and 1.0.

Mean training-only balanced accuracy chooses the QSVC selector, circuit and C
within each cohort and budget. The RBF SVM chooses C and gamma using the same
folds and the QSVC-selected feature-selection method. The final pair shares one
preprocessor fitted on the entire cohort, so its selected columns and transformed
inputs are identical. The report retains all validation candidates with their
fold scores, means and standard deviations. It also reports a baseline that
always predicts the majority class in the training cohort.

The original test partition has been inspected, so these scores are exploratory.
The test scores do not choose settings. Validation means are tuning scores, and
the fold standard deviations describe variation across folds. They are not
confidence intervals. Fit and prediction times include the corresponding shared
preprocessing time for each model. Joint search time is reported separately.
Simulation timings do not represent quantum hardware performance.

### Verified workbook run

The workbook SHA-256 matched the original benchmark. All six pairs used the
same 136 test records. The table reports held-out balanced accuracy, rounded
to one decimal. The majority-class baseline achieved 50.0% in each pair.

| Training records | Symptom inputs | RBF SVM | QSVC |
|---:|---:|---:|---:|
| 96 | 2 | 73.0% | 73.0% |
| 96 | 4 | 77.3% | 76.1% |
| 160 | 2 | 79.5% | 79.5% |
| 160 | 4 | 83.2% | 83.8% |
| 240 | 2 | 79.5% | 79.5% |
| 240 | 4 | 79.4% | 81.1% |

ANOVA was selected by QSVC training validation in all six configurations. The
four-input 160- and 240-record QSVC fits used two repetitions and full
entanglement. The four-input test scores did not increase monotonically with
cohort size. This single fixed partition provides no independent estimate of
a quantum advantage.
