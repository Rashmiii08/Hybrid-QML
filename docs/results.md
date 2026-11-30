# PCOS workbook experiment results

## Dataset and split

- Source workbook: `PCOS_data_without_infertility.xlsx`. Data came from `Full_new`, one of 2 worksheets.
- SHA-256: `b663ec9f491be419718e0935eb1c5b6c4923b527282230a73cfc9aca8533f742`.
- The worksheet contains 541 records and 45 columns. The binary target `PCOS (Y/N)` contains 177 positive and 364 negative labels.
- The fixed feature allowlist retains 36 inputs for the diagnostic-assisted scenario. The symptom and clinical scenarios use 13 and 30 inputs, respectively. Both identifier columns, pregnancy-related fields, marriage duration, and the trailing unnamed column are excluded. No repeated identifiers, duplicate records, or exact target copies were found.
- Three retained fields each have one missing value after parsing and code validation: cycle regularity, fast food, and AMH. Imputation fits inside training folds.
- Source anomalies include a zero cycle-length value and unusually large lab values. They remain in the run because the workbook does not establish reliable corrections. Inspect these variables before clinical interpretation.
- The seed is 42. The stratified split uses 405 training and 136 held-out records. Models are tuned using three training-only folds scored on balanced accuracy.
- The matched comparisons use 96 training and 36 held-out records. Both classifiers in a pair receive identical rows, selected features, and scaling. AMH and ultrasound measurements appear only in the diagnostic-assisted scenario due to overlap with diagnostic criteria.

## Held-out results

Each time is measured in seconds on this run. Fit time covers the final refit; prediction time covers one test batch. Search time includes cross-validation and refit. Simulation timings describe this Linux machine with Python 3.12.14 and x86_64 architecture. Package versions are recorded in the local run report.

## Symptom and demographic · Matched kernel comparison

| Model | Inputs | Accuracy | Sensitivity | Specificity | F1 | Fit (s) | Predict (s) | Search (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Matched RBF SVM | 2 | 58.3% | 75.0% | 50.0% | 0.545 | 0.0042 | 0.0013 | 0.069 |
| QSVC | 2 | 58.3% | 75.0% | 50.0% | 0.545 | 0.0358 | 0.0138 | 0.304 |
| Matched RBF SVM | 4 | 55.6% | 75.0% | 45.8% | 0.529 | 0.0044 | 0.0011 | 0.066 |
| QSVC | 4 | 63.9% | 75.0% | 58.3% | 0.581 | 0.0438 | 0.0226 | 0.518 |

Matched inputs:

- 2 inputs: Weight gain(Y/N), Skin darkening (Y/N)
- 4 inputs: Cycle(R/I), Weight gain(Y/N), hair growth(Y/N), Skin darkening (Y/N)

## Symptom and demographic · Classical benchmarks

| Model | Inputs | Accuracy | Sensitivity | Specificity | F1 | Fit (s) | Predict (s) | Search (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 13 | 86.0% | 81.8% | 88.0% | 0.791 | 0.0104 | 0.0033 | 0.179 |
| Logistic Regression | 2 | 78.7% | 81.8% | 77.2% | 0.713 | 0.0071 | 0.0167 | 0.108 |
| Logistic Regression | 4 | 85.3% | 79.5% | 88.0% | 0.778 | 0.0074 | 0.0018 | 0.140 |
| Logistic Regression | 6 | 84.6% | 81.8% | 85.9% | 0.774 | 0.0325 | 0.0026 | 0.167 |
| Logistic Regression | 8 | 86.0% | 81.8% | 88.0% | 0.791 | 0.0100 | 0.0030 | 0.168 |
| SVM | 13 | 88.2% | 81.8% | 91.3% | 0.818 | 0.0103 | 0.0045 | 0.146 |
| SVM | 2 | 78.7% | 81.8% | 77.2% | 0.713 | 0.0070 | 0.0025 | 0.112 |
| SVM | 4 | 84.6% | 75.0% | 89.1% | 0.759 | 0.0113 | 0.0058 | 0.126 |
| SVM | 6 | 83.1% | 79.5% | 84.8% | 0.753 | 0.0097 | 0.0043 | 0.125 |
| SVM | 8 | 83.8% | 79.5% | 85.9% | 0.761 | 0.0121 | 0.0037 | 0.168 |
| Random Forest | 13 | 86.8% | 77.3% | 91.3% | 0.791 | 0.1221 | 0.0078 | 1.330 |
| Random Forest | 2 | 78.7% | 81.8% | 77.2% | 0.713 | 0.1037 | 0.0060 | 1.075 |
| Random Forest | 4 | 84.6% | 75.0% | 89.1% | 0.759 | 0.1053 | 0.0068 | 1.111 |
| Random Forest | 6 | 86.0% | 79.5% | 89.1% | 0.787 | 0.1226 | 0.0076 | 1.223 |
| Random Forest | 8 | 86.0% | 79.5% | 89.1% | 0.787 | 0.1194 | 0.0071 | 1.562 |

## Clinical and laboratory · Matched kernel comparison

| Model | Inputs | Accuracy | Sensitivity | Specificity | F1 | Fit (s) | Predict (s) | Search (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Matched RBF SVM | 2 | 58.3% | 75.0% | 50.0% | 0.545 | 0.0042 | 0.0011 | 0.066 |
| QSVC | 2 | 58.3% | 75.0% | 50.0% | 0.545 | 0.0349 | 0.0142 | 0.332 |
| Matched RBF SVM | 4 | 55.6% | 75.0% | 45.8% | 0.529 | 0.0047 | 0.0012 | 0.066 |
| QSVC | 4 | 63.9% | 75.0% | 58.3% | 0.581 | 0.0475 | 0.0206 | 0.447 |

Matched inputs:

- 2 inputs: Weight gain(Y/N), Skin darkening (Y/N)
- 4 inputs: Cycle(R/I), Weight gain(Y/N), hair growth(Y/N), Skin darkening (Y/N)

## Clinical and laboratory · Classical benchmarks

| Model | Inputs | Accuracy | Sensitivity | Specificity | F1 | Fit (s) | Predict (s) | Search (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 30 | 85.3% | 81.8% | 87.0% | 0.783 | 0.0167 | 0.0031 | 0.186 |
| Logistic Regression | 2 | 78.7% | 81.8% | 77.2% | 0.713 | 0.0066 | 0.0018 | 0.129 |
| Logistic Regression | 4 | 85.3% | 79.5% | 88.0% | 0.778 | 0.0079 | 0.0018 | 0.171 |
| Logistic Regression | 6 | 84.6% | 81.8% | 85.9% | 0.774 | 0.0103 | 0.0019 | 0.179 |
| Logistic Regression | 8 | 84.6% | 81.8% | 85.9% | 0.774 | 0.0123 | 0.0028 | 0.212 |
| SVM | 30 | 85.3% | 79.5% | 88.0% | 0.778 | 0.0129 | 0.0052 | 0.177 |
| SVM | 2 | 78.7% | 81.8% | 77.2% | 0.713 | 0.0070 | 0.0023 | 0.118 |
| SVM | 4 | 84.6% | 75.0% | 89.1% | 0.759 | 0.0089 | 0.0026 | 0.131 |
| SVM | 6 | 83.1% | 79.5% | 84.8% | 0.753 | 0.0094 | 0.0027 | 0.144 |
| SVM | 8 | 85.3% | 81.8% | 87.0% | 0.783 | 0.0118 | 0.0048 | 0.172 |
| Random Forest | 30 | 86.0% | 77.3% | 90.2% | 0.782 | 0.1413 | 0.0075 | 1.510 |
| Random Forest | 2 | 78.7% | 81.8% | 77.2% | 0.713 | 0.1954 | 0.0101 | 1.269 |
| Random Forest | 4 | 84.6% | 75.0% | 89.1% | 0.759 | 0.1069 | 0.0065 | 1.524 |
| Random Forest | 6 | 86.0% | 79.5% | 89.1% | 0.787 | 0.1093 | 0.0062 | 1.165 |
| Random Forest | 8 | 85.3% | 77.3% | 89.1% | 0.773 | 0.1134 | 0.0071 | 1.229 |

## Diagnostic-assisted · Matched kernel comparison

| Model | Inputs | Accuracy | Sensitivity | Specificity | F1 | Fit (s) | Predict (s) | Search (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Matched RBF SVM | 2 | 77.8% | 66.7% | 83.3% | 0.667 | 0.0046 | 0.0013 | 0.069 |
| QSVC | 2 | 72.2% | 66.7% | 75.0% | 0.615 | 0.0597 | 0.0327 | 0.584 |
| Matched RBF SVM | 4 | 61.1% | 83.3% | 50.0% | 0.588 | 0.0045 | 0.0011 | 0.071 |
| QSVC | 4 | 63.9% | 50.0% | 70.8% | 0.480 | 0.0771 | 0.0653 | 0.948 |

Matched inputs:

- 2 inputs: Follicle No. (L), Follicle No. (R)
- 4 inputs: Weight gain(Y/N), Skin darkening (Y/N), Follicle No. (L), Follicle No. (R)

## Diagnostic-assisted · Classical benchmarks

| Model | Inputs | Accuracy | Sensitivity | Specificity | F1 | Fit (s) | Predict (s) | Search (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 36 | 87.5% | 86.4% | 88.0% | 0.817 | 0.0090 | 0.0030 | 0.207 |
| Logistic Regression | 2 | 82.4% | 81.8% | 82.6% | 0.750 | 0.0061 | 0.0014 | 0.122 |
| Logistic Regression | 4 | 88.2% | 88.6% | 88.0% | 0.830 | 0.0087 | 0.0031 | 0.181 |
| Logistic Regression | 6 | 90.4% | 84.1% | 93.5% | 0.851 | 0.0288 | 0.0026 | 0.204 |
| Logistic Regression | 8 | 91.2% | 86.4% | 93.5% | 0.864 | 0.0390 | 0.0033 | 0.196 |
| SVM | 36 | 86.8% | 77.3% | 91.3% | 0.791 | 0.0129 | 0.0059 | 0.175 |
| SVM | 2 | 82.4% | 77.3% | 84.8% | 0.739 | 0.0070 | 0.0020 | 0.100 |
| SVM | 4 | 88.2% | 81.8% | 91.3% | 0.818 | 0.0088 | 0.0032 | 0.130 |
| SVM | 6 | 88.2% | 84.1% | 90.2% | 0.822 | 0.0100 | 0.0034 | 0.139 |
| SVM | 8 | 91.2% | 84.1% | 94.6% | 0.860 | 0.0105 | 0.0034 | 0.146 |
| Random Forest | 36 | 89.0% | 79.5% | 93.5% | 0.824 | 0.1454 | 0.0084 | 1.544 |
| Random Forest | 2 | 81.6% | 72.7% | 85.9% | 0.719 | 0.1195 | 0.0060 | 1.252 |
| Random Forest | 4 | 89.0% | 81.8% | 92.4% | 0.828 | 0.1167 | 0.0073 | 1.245 |
| Random Forest | 6 | 89.7% | 81.8% | 93.5% | 0.837 | 0.1120 | 0.0069 | 1.229 |
| Random Forest | 8 | 88.2% | 79.5% | 92.4% | 0.814 | 0.1148 | 0.0079 | 1.225 |

These are retrospective classification results from one held-out split. The matched test subset contains 36 records, so one changed prediction shifts accuracy by 2.8 percentage points. The exact simulator timings do not measure quantum hardware speed. The local Streamlit dashboard includes precision, ROC AUC, confusion matrices, and held-out permutation importance.
