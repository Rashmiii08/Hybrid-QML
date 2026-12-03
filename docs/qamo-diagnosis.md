# QAMO-FS diagnosis (read-only follow-up)

This follow-up does **not** change QAMO-FS, evaluation folds, models, or experimental outcomes. It produces a fold-by-fold view of the **saved** study decisions.

## Run

From the project root, once the existing experiment has completed:

```powershell
.\.venv\Scripts\python.exe -m pcos.qamo_diagnose --report runs/pcos_qamo_fs/report.json > qamo_diagnosis.json
.\.venv\Scripts\python.exe -m pytest tests/test_qamo_diagnose.py -q
```

The report is intentionally not committed to GitHub; it contains experiment-specific dataset-derived results. Use a different path if your report was saved elsewhere.

## What to inspect

- **Selected adaptive budget** and **outer-fold feature set** (compare across folds).
- **Highest inner-CV balanced-accuracy candidate** versus the candidate chosen by the cost-aware Pareto rule.
- **ANOVA / mutual-information outer-fold baselines** at the adaptive method's selected budget.
- Where different feature sets or circuits were chosen and whether cheaper selections correspond to lower outer-fold balanced accuracy.

The diagnostic prints **recorded** inner/outer decisions. Do not use outer-fold comparisons from this retrospective analysis to tune a new selection rule and then cite the same outer folds as untouched validation. Any follow-up rule must be frozen before a new evaluation, and the earlier workbook's use in the research must be disclosed.

## Initial code audit (hypotheses, not established causes)

1. Candidate feature subsets are drawn from ANOVA/MI top-k and single rank swaps only; the quantum-aware search is limited to this neighborhood.
2. The chosen candidate is within 1 percentage point of the best inner balanced accuracy and 2 points of best inner sensitivity; after that it prefers smaller budgets and estimated computational work.
3. The 'work' quantity is a deterministic proxy, **not** measured hardware costs or total selection-search time.
4. Feature count and qubit count are redundant when one feature maps to one qubit; they do not provide independent optimization objectives.
5. Three outer folds from 240 selected records are too few to establish reliable generalization improvement.

Next experiment: first review these diagnostics and predefine one simpler decision rule and its trade-offs. Compare it against unchanged QAMO-FS and ANOVA/MI on a newly specified evaluation plan. The existing 240-record results are exploratory evidence, **not** independent confirmation for a modified rule.
