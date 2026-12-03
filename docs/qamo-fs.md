# Quantum-Aware Multi-Objective Feature Selection for PCOS

**Research question.** Can a bounded search informed by a quantum kernel improve
the trade-off among PCOS classification performance, sensitivity, feature count,
qubits, and computation? This is a proposed project method. Its research value
depends on how it compares with the baselines.

Quantum feature maps and fidelity kernels are established approaches. They
make feature encoding part of the classifier, motivating the question of whether
a univariate feature ranking suits a particular kernel. Optimizing multiple
criteria is also an established idea. The contribution investigated here is
the specific bounded search, resource proxy, and matched PCOS evaluation.
[Quantum feature spaces](https://doi.org/10.1038/s41586-019-0980-2)
[Qiskit fidelity statevector kernel](https://qiskit-community.github.io/qiskit-machine-learning/stubs/qiskit_machine_learning.kernels.FidelityStatevectorKernel.html)

## Design

- The workbook hash matches the original 541-record benchmark. A fixed seed-42
  stratified draw of 240 records bounds laptop computation. All methods use the
  same three outer folds of 160 training and 80 evaluation records. Each outer
  training partition receives a separate two-fold stratified search. The cohort
  and outer evaluation fold are fixed before any feature or model tuning.
- The existing symptom allowlist excludes identifiers, AMH and ultrasound.
  The workbook label is recorded PCOS status. Candidate generation, median
  imputation and clipping to the training-derived angular range are fitted
  separately on each inner training fold. Final preprocessing is refitted on
  the outer training partition. Class weights are balanced. The original
  diagnostic-assisted analysis is preserved as a separate experiment.
- For each budget from two to four, start with fold-local ANOVA and mutual
  information rankings. For each ranking, evaluate the top k and a second
  subset that exchanges rank k with rank k+1. This bounds the search to four
  recipes per budget. The selected recipe may return different columns when
  refitted on a different training partition.
- Score each recipe with a ZZ fidelity kernel, one or two repetitions, and
  linear or full entanglement. Two-qubit linear and full have the same edge,
  so only linear is used there. Grid-search QSVC C on 0.1, 1 and 10 and
  retain the best mean inner balanced accuracy, breaking ties by sensitivity.
  Inner searches reuse the Qiskit fidelity matrices across C values. Outer
  evaluation fits Qiskit QSVC with the exact statevector backend.
- For each recipe and circuit, maximize mean inner balanced accuracy, mean
  sensitivity and feature stability. Stability is mean pairwise Jaccard
  similarity between the selected fold feature sets. Minimize the number of
  features, number of qubits, and a deterministic work proxy. One feature
  maps to one qubit, so the two count objectives are redundant here. The
  proxy is the sum of train and validation matrix entries across inner folds,
  multiplied by 2^qubits, repetitions and (qubits + ZZ edges). It does not
  predict hardware duration. Measured kernel seconds and calls are also
  recorded, but timing noise does not choose candidates.
- Keep candidates for which no other candidate is at least as good in every
  objective and strictly better in one. From that Pareto frontier, retain
  candidates within one percentage point of its best balanced accuracy,
  then within two points of the best sensitivity among those candidates.
  Prefer fewer features, lower proxy work, higher stability, higher balanced
  accuracy and higher sensitivity, in that order. Exact ties keep the first
  candidate in deterministic budget, recipe, repetition and topology order.
  Apply this rule within each fixed budget and separately across all budgets
  for the adaptive QSVC assessment.
- ANOVA and mutual information baselines select their best QSVC circuit and C
  by inner balanced accuracy and sensitivity. For each feature method and
  budget, tune classical logistic regression C, RBF SVM C/gamma, and random
  forest depth and minimum leaf size on the same inner rows and recipe.
  Classical and quantum models within a method and budget use the same
  refitted feature set and angle preprocessing on identical outer rows.
  Boosting and alternative Pauli maps were left outside this bounded study.
- The JSON includes outer accuracy, balanced accuracy, sensitivity,
  specificity, precision, F1, ROC AUC, confusion matrices, inner scores and
  variability, fit/prediction time, kernel time, calls and matrix entries.
  Matrix entries describe requested matrix dimensions, not unique circuits.
  Timing measures local classical simulation. Outer cross-validation
  variability is descriptive. Three correlated folds do not establish
  defensible confidence intervals.

[Scikit-learn nested CV explanation](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html)

## Verified results

The 240-record run completed 108 fixed-budget outer evaluations and three
adaptive-budget QSVC evaluations. Cells below show mean balanced accuracy
± sample standard deviation across the three outer folds.

| Model | Features | ANOVA | Mutual information | QAMO-FS |
|---|---:|---:|---:|---:|
| Logistic Regression | 2 | 72.4% ± 3.4 pp | 66.3% ± 5.0 pp | 72.4% ± 3.4 pp |
| Logistic Regression | 3 | 69.8% ± 5.4 pp | 70.3% ± 9.8 pp | 69.3% ± 5.7 pp |
| Logistic Regression | 4 | 77.7% ± 5.2 pp | 72.4% ± 7.1 pp | 76.5% ± 3.9 pp |
| RBF SVM | 2 | 72.4% ± 3.4 pp | 67.6% ± 6.2 pp | 72.4% ± 3.4 pp |
| RBF SVM | 3 | 72.5% ± 7.1 pp | 72.2% ± 9.2 pp | 67.0% ± 2.1 pp |
| RBF SVM | 4 | 79.4% ± 5.0 pp | 73.2% ± 7.7 pp | 76.2% ± 0.9 pp |
| Random Forest | 2 | 72.4% ± 3.4 pp | 72.7% ± 5.5 pp | 72.4% ± 3.4 pp |
| Random Forest | 3 | 72.4% ± 7.1 pp | 74.1% ± 6.9 pp | 69.2% ± 5.6 pp |
| Random Forest | 4 | 78.4% ± 9.3 pp | 73.7% ± 7.5 pp | 74.6% ± 5.8 pp |
| QSVC | 2 | 72.4% ± 3.4 pp | 65.0% ± 6.6 pp | 72.4% ± 3.4 pp |
| QSVC | 3 | 69.3% ± 5.0 pp | 73.1% ± 5.9 pp | 66.2% ± 1.6 pp |
| QSVC | 4 | 79.7% ± 4.2 pp | 73.7% ± 3.9 pp | 75.7% ± 1.7 pp |

Four-feature QAMO-FS QSVC averaged 75.7% balanced accuracy, below ANOVA QSVC
at 79.7% and above mutual-information QSVC at 73.7%. Compared with ANOVA,
mean sensitivity was the same to one decimal (74.8%), while specificity
fell from 84.5% to 76.5%. Mean simulated kernel time was about 0.19 s for
QAMO-FS versus 0.20 s for ANOVA in that configuration. At two features,
QAMO-FS and ANOVA tied on balanced accuracy. The adaptive search selected
three features in all three folds and averaged 66.2%.

The inner-fold trade-off rule did not transfer into a consistent outer-fold
benefit. The small, single-source sample and the variation in sensitivity and
specificity make it hard to distinguish a useful trade-off from sampling
variation. The original 91.2% diagnostic-assisted ordinary accuracy and
83.8% exploratory QSVC balanced accuracy use different data or feature
configurations and should be read separately. Nested CV controls tuning
within this analysis, but the same workbook has informed previous studies.
A larger preregistered evaluation and an external cohort would provide
stronger evidence. These retrospective results do not establish clinical
screening utility or quantum advantage.
