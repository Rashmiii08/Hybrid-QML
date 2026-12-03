# Controlled repeated-inner cross-validation follow-up

## Protocol

The original exploratory QAMO-FS analysis at `5ddda9d` showed a gap between
selected inner-validation balanced accuracy and outer balanced accuracy. This
follow-up tests whether a larger inner validation design produces better
outer-fold selections. The protocol was fixed before any full-run outer
scores were inspected.

- Use all 541 workbook records, the existing symptom allowlist, and five
  shuffled stratified outer folds with seed 42. All five configurations
  receive identical training and test rows within each outer fold. The
  report stores ordered row hashes for the match.
- Run original adaptive QAMO-FS with two shuffled stratified inner folds.
  Run repeated-inner adaptive QAMO-FS with three stratified folds and three
  repeats. All splitters use seed 42. Compare fixed-budget ANOVA QSVC at
  two, three, and four features using the repeated search's corresponding
  ANOVA candidates and the same circuit and C tuning grid.
- Reuse the original recipes, fold-fitted median imputation and angle scaling,
  ZZ configurations, regularization grid, class weighting, Pareto objectives,
  selection windows, and tie-breaks. Complete both searches before scoring
  the outer fold. The original protocol here is rerun on the newly shared
  folds. Its results differ in setup from the historical 240-record study.
- The primary comparison is repeated-inner minus original adaptive **outer
  balanced accuracy**, paired by fold. Secondary measurements include
  sensitivity, specificity, features, qubit count, Jaccard feature stability,
  deterministic work proxy, simulated kernel time, and total search time.
  The raw JSON also records the inner scores, circuit settings, row hashes,
  and selection metrics.
- The work proxy sums across all inner splits for the selected candidate.
  It grows with the number and size of those splits. The search-level
  kernel time and calls cover every candidate, and outer kernel time covers
  final fit and prediction. ANOVA shares the repeated search, so assigning
  the entire repeated search time to each ANOVA baseline would triple-count
  work. Parallel worker timings depend on machine load.

## Computation checks

The 60-record, two-outer-fold smoke run exercised all candidate configurations.
The saved smoke report confirmed that the methods shared rows and that each
outer fold used 160 original and 720 repeated inner kernel matrix calls. Some
small smoke folds produced ANOVA divide-by-zero warnings from features with no
within-class variance. The run and artifact checks passed.

The full run was planned for 4,400 inner matrix calls, exclusive of outer fit,
prediction, and score calculations. A representative benchmark of all budgets
and circuit shapes projected about 18 minutes of serial kernel time before
feature ranking and SVM fitting. Independent outer folds can run in parallel.

## Interpretation

The repeated protocol changes both the number of splits and the fraction of
the outer training data available to each inner fit. The comparison estimates
the joint effect of that validation change. It cannot isolate repetition alone.
The workbook has informed earlier research. The analysis is exploratory, and
five dependent outer folds are too few for a strong inferential claim. Fold
differences are shown directly. Timings describe local statevector simulation.
The preserved median imputation can create a fractional category value. In
the original protocol's second inner split of outer fold 5, it imputed
`0.5` for missing fast-food responses. The existing mutual-information
implementation emitted a warning for that input. Both protocols used the
same preprocessing definition, and no warning-driven changes were made.
The study does not establish independent validation, clinical readiness, or
quantum advantage.

## Verified full-workbook results

Outer-fold balanced accuracy is shown below. ANOVA used the repeated inner
search at each fixed feature budget. Differences use unrounded scores.

| Fold | Original adaptive | Repeated-inner adaptive | Difference (pp) | ANOVA 2 | ANOVA 3 | ANOVA 4 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 80.63% | 84.11% | +3.48 | 71.08% | 81.32% | 84.11% |
| 2 | 80.29% | 82.47% | +2.17 | 76.93% | 78.75% | 80.29% |
| 3 | 88.86% | 80.47% | -8.40 | 83.95% | 85.95% | 87.32% |
| 4 | 77.67% | 78.92% | +1.25 | 76.30% | 76.87% | 76.87% |
| 5 | 76.39% | 79.86% | +3.47 | 73.61% | 76.39% | 79.86% |

The mean paired change was **+0.40 percentage points**, with sample standard
deviation **5.00 points** across folds. Four folds improved, and fold 3
declined by **8.40 points**. This is a small mean change relative to fold
variation. Repeated-inner QAMO-FS averaged **81.17%** balanced accuracy,
below four-feature ANOVA QSVC at **81.69%**.

| Method | Mean balanced accuracy | Sensitivity | Specificity | Qubits by fold | Outer kernel (s) |
|---|---:|---:|---:|---|---:|
| Original adaptive QAMO-FS | 80.77% | 77.48% | 84.06% | 4, 4, 4, 4, 3 | 1.453 |
| Repeated-inner adaptive QAMO-FS | 81.17% | 78.54% | 83.79% | 4, 4, 4, 4, 4 | 1.437 |
| Repeated-inner ANOVA QSVC (2) | 76.37% | 78.57% | 74.18% | 2, 2, 2, 2, 2 | 1.055 |
| Repeated-inner ANOVA QSVC (3) | 79.85% | 72.90% | 86.80% | 3, 3, 3, 3, 3 | 1.175 |
| Repeated-inner ANOVA QSVC (4) | 81.69% | 77.40% | 85.99% | 4, 4, 4, 4, 4 | 1.423 |

The repeated method selected four qubits in all five folds, so the observed
sensitivity gain came without a reduction in feature count. Mean search time
was 90.5 seconds per outer fold for the original protocol and 366.3 seconds for
the repeated protocol, including ANOVA candidate selection. The full study
took 8 minutes 33 seconds of wall-clock time with five concurrent workers.
The raw report contains selected features, stability, work, measured kernel
times, and confusion matrices for every method and fold. This result suggests
limited reliability gains relative to the added computation on this workbook.
