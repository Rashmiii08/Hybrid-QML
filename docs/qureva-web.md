# Qureva AI web demonstration

This frontend reads the existing SIH26139 PCOS experiments. The assessment
operates on fictional examples, and the research views show aggregated evidence
from a previously studied workbook.

## Windows setup

Install Python 3.12 and Node.js 22 or later. Open PowerShell at the repository
root and use the two commands in the [README](../README.md#qureva-ai-web-demonstration)
to start the API and frontend in separate terminals. The API binds to
`127.0.0.1:8765`, and Vite on `127.0.0.1:5173` proxies same-origin API requests.
For a production build, run `npm run build` from `web`, then `npm run preview`
and open the localhost address printed by Vite while the API stays running.

Restore only artifacts from your own trusted run:

| Path | Required for |
|---|---|
| `runs/pcos/report.json` and model bundles | Dataset, original benchmarks, assessment, explanations, and saved-model circuits |
| `runs/pcos_qsvc_study/report.json` | Direct matched classical versus QSVC comparisons |
| `runs/pcos_qamo_fs/report.json` | Recorded 2–4 qubit configurations and initial Pareto analysis |
| `runs/pcos_qamo_repeated_cv/report.json` | Full-workbook findings and search-time comparison |

The raw workbook is unnecessary for the demo. All run directories remain
excluded from Git. Restore the files locally or copy them privately from your
existing workspace. Loading an untrusted Joblib bundle can run Python code.
The environment variables `PCOS_RUN_DIR`, `PCOS_STUDY_DIR`, `PCOS_QAMO_DIR`,
and `PCOS_QAMO_REPEATED_DIR` can point the API to other trusted directories.
Artifact names are resolved through the saved benchmark catalog. The API
returns summaries rather than raw model files, row-level labels, or predictions
from the original reports. The fictional assessment result stays in browser
memory until the app reloads. There is no persistence or user account storage.

## Six-minute demo

1. Open **Command center**. Show the 541 cleaned records and the existing 57
   benchmark experiments. Explain the two branches of the model pipeline.
2. Select **Start Assessment** and **Try a fictional example**. Review the
   fields, go back to edit one if helpful, and run the model. Repeat with a
   symptom-based QSVC from the model selector. Explain that blank fields
   use stored imputation and that the output is a research classification.
3. In **Model comparison**, change the feature budget and select fit time.
   The saved comparisons share records, features and preprocessing.
4. In **Circuit explorer**, change the feature budget and click a phase gate
   or a controlled-X operation. The saved-model option reads its gate sequence
   from the actual bundle. Recorded QAMO-FS configurations reconstruct the
   feature map without running training or a patient prediction.
5. In **Explainable AI**, choose a saved experiment. Explain that permutation
   importance measures performance change across a dataset. It cannot explain
   an individual's output.
6. In **Research insights**, use **QAMO-FS analysis** and **Computational
   efficiency** together. The full-workbook averages are 80.77% for original
   adaptive QAMO-FS, 81.17% for repeated-inner QAMO-FS, and 81.69% for
   four-feature ANOVA QSVC. The paired mean improvement was 0.40 points,
   with mixed fold results and longer searches. [Verified study](qamo-repeated-cv.md)

## Repository layout

- `pcos/api.py` serves aggregate data, trusted model metadata, prediction,
  global permutation importance, matched results, and Qiskit gate descriptions.
- `pcos/predict.py` and the existing model pipeline remain the authority for
  inference and preprocessing. `app.py` is the Streamlit fallback.
- `web/src/api.ts` holds the typed API client. `main.tsx` defines navigation
  and layout. `assessment.tsx` contains the wizard and result screen.
  `research.tsx` contains the charts, circuit, and research tabs.
  `ui.tsx` and `style.css` provide shared presentation.
- `tests/test_api.py` verifies the API with isolated fixtures.
  `web/e2e/demo.spec.ts` verifies browser flows with the local servers running.

## Verify

With the Python dependencies installed, run
` .\.venv\Scripts\python.exe -m pytest -q ` from the project root. In `web`,
run `npm run build`. With both servers running and the original reports in
place, run `npx playwright install chromium` followed by `npm run test:e2e`.
Use the Streamlit fallback with
` .\.venv\Scripts\python.exe -m streamlit run app.py ` from the repository root.

The analysis is retrospective and exploratory. The interface does not present
calibrated probabilities, individual causal explanations, or physical quantum
execution. Local simulation timings do not establish hardware acceleration.
