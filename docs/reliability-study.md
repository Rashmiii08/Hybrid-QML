# Exploratory PCOS reliability study

## Design

The new analysis uses the same 541-record workbook and the 13 existing
symptom and demographic fields. The audit confirmed that the workbook hash
matches the saved benchmarks. Identifier exclusion and cleaning come from
the existing dataset loader. Only aggregate results leave the runner.

Five stratified outer folds use seed 42. Each outer training partition is
split into 65% model fit, 17.5% sigmoid calibration, and 17.5% decision-policy
selection, with rounding to whole records. No rows cross these partitions
within a fold. Held-out scores are aggregated across the five folds. The
workbook previously informed development, so the study remains exploratory.
The splits use fewer fit rows than the classical optimization study. Its
scores answer a different question and should be kept separate.

Predefined configurations are balanced logistic regression and random
forest on all symptom fields, matched RBF SVM and Qiskit QSVC on four
training-selected ANOVA fields, and logistic regression fitted to the same
four fields. The SVM and QSVC share training rows, columns, imputation,
and angle scaling. The classical and quantum kernels use their existing
default settings. QSVC uses a one-repetition linear ZZ map and local
statevector fidelity. The matched logistic model uses its existing
one-hot preprocessing. There is no outer-outcome search for a model or setting.

For each model a sigmoid fit on calibration scores produces experimental
probability estimates. Logistic and margin-based SVMs use decision scores
as sigmoid inputs. Random forest uses its positive vote fraction. Native
logistic and forest probabilities are compared with calibrated scores using
Brier loss. Raw SVM and QSVC margins support ranking metrics and their native
class rules. They have no native Brier score. Two equally weighted averages
compare SVM plus logistic with SVM plus QSVC. The component outputs are
calibrated separately, and the averages do not receive a second calibration.

Each decision policy chooses the threshold with highest balanced accuracy
on the policy rows from 0.20 to 0.80 in increments of 0.05. Ties prefer the
threshold nearest 0.50, then the smaller threshold. The abstention rule
learns minimum absolute distance from that threshold for targets of 60%,
70%, 80%, 90%, and 100% retention on policy rows. Ties can retain extra rows.
Actual outer coverage is separately reported and need not equal its target.
Selective scores describe retained cases. Missing class metrics in a
retained fold are marked undefined. The threshold sweep is descriptive
and was never used to choose a threshold. The agreement gate retains cases
where both tuned matched SVM and QSVC assign the same class. A classical
confidence gate targets its policy-set coverage for comparison.

Calibration, selective prediction, and kernel classifiers are established
methods. The project contribution is a controlled same-row comparison of
these reliability policies on the symptom-only PCOS task. There is no
prior-art or patentability assessment.
[Calibration reference](https://scikit-learn.org/stable/modules/calibration.html)

## Verified results

### Calibration at the default decision rule

| Model | Native balanced accuracy | Calibrated balanced accuracy | Native Brier | Calibrated Brier |
|---|---:|---:|---:|---:|
| Full logistic | 80.47% | 80.37% | 0.1305 | 0.1203 |
| Full random forest | 77.65% | 74.10% | 0.1267 | 0.1421 |
| Matched RBF SVM | 79.89% | 79.89% | — | 0.1430 |
| Matched QSVC | 77.24% | 78.28% | — | 0.1462 |
| Matched logistic | 81.30% | 78.43% | 0.1377 | 0.1288 |
| Classical average | — | 79.89% | — | 0.1315 |
| Hybrid average | — | 79.71% | — | 0.1398 |

### Tuned thresholds at the 80% policy target

| Model | Observed coverage | Retained accuracy | Retained balanced accuracy ± fold SD (pp) | Sensitivity | Specificity | F1 | ROC AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full logistic | 79.67% | 88.12% | 86.33% ± 4.20 | 81.65% | 91.01% | 0.815 | 0.909 |
| Full random forest | 77.07% | 85.70% | 85.07% ± 2.70 | 84.39% | 85.75% | 0.798 | 0.912 |
| Matched RBF SVM | 81.69% | 85.49% | 78.76% ± 7.79 | 65.50% | 92.01% | 0.700 | 0.817 |
| Matched QSVC | 80.03% | 84.99% | 82.82% ± 3.72 | 77.95% | 87.68% | 0.762 | 0.840 |
| Matched logistic | 84.84% | 86.71% | 84.04% ± 3.09 | 77.68% | 90.41% | 0.784 | 0.877 |
| Classical average | 78.19% | 86.22% | 80.76% ± 3.38 | 70.93% | 90.59% | 0.742 | 0.858 |
| Hybrid average | 81.69% | 85.57% | 83.57% ± 4.21 | 78.46% | 88.68% | 0.780 | 0.853 |

Full-symptom logistic regression lowered Brier loss from 0.1305 to 0.1203
after calibration. Forest calibration worsened Brier loss from 0.1267 to
0.1421. At its tuned threshold, logistic regression reached 79.35% balanced
accuracy at full coverage. Its 80% target retained 79.67% of evaluation
records and achieved 86.33% balanced accuracy on those retained.
Threshold tuning by itself did not improve logistic regression's full
coverage balanced accuracy in this run.

At the 80% target, the hybrid average reached 83.57% retained balanced
accuracy at 81.69% coverage. The matched classical average reached
80.76% at 78.19% coverage and had higher retained ordinary accuracy
(86.22% versus 85.57%). Their retained records differ. At full coverage,
hybrid Brier loss was worse (0.1398 versus 0.1315), and the strong
full-symptom logistic model remained the better overall reliability baseline.
There is no consistent benefit from adding the simulated quantum kernel.

The SVM and QSVC disagreed on 42 records. SVM was correct on 28 and QSVC
on 14. The agreement gate retained 92.24% on average and reached 82.24%
mean balanced accuracy on retained records. The classical confidence gate
targeted the agreement rate on the policy partition and actually retained
93.53%, with 80.67% balanced accuracy. Its retained ordinary accuracy was
slightly higher (84.16% versus 83.81%). The difference in actual coverage
prevents treating either rule as a same-coverage winner.

**Demo recommendation.** If the reliability study is shown with fictional
inputs, illustrate the calibrated full-symptom logistic policy with abstention.
Show the observed coverage beside every retained score. The existing frontend
and saved demo models remain intact. The study does not export an operational
prediction model or establish the reliability of individual probabilities.

Fold variation is descriptive because outer training sets overlap. Calibration
and policy partitions are small and share the same source distribution.
Model shifts, external calibration, clinical validity, and improvement on
future cases remain unverified.

## Reproduce

From the existing Windows environment:

```powershell
.\.venv\Scripts\python.exe -m pcos.reliability --data data\PCOS_data_without_infertility.xlsx --sheet Full_new --output runs\pcos_reliability_study
.\.venv\Scripts\python.exe -m pytest -q
```

Use a fresh output directory. Add `--smoke` for a 90-record check.
The output contains `report.json`, `calibration.png`, `threshold-tradeoff.png`,
`risk-coverage.png`, and `retained-confusion.png`. The report contains
per-fold thresholds, sample counts, anonymous row-position hashes,
confusion matrices, and means and fold deviations.
