# Qureva AI web demonstration

Qureva AI is a CSE mini-project for hybrid quantum-classical PCOS research.
The frontend reads the saved experiments. The assessment operates on fictional
examples, and the research views show aggregated evidence from a previously
studied workbook.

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

## Reliability assessment add-on

Open **Research insights → Reliability** to see the verified full-workbook
report. The dashboard separates the calibrated default rule at full coverage
from the scores on cases retained by each abstention policy. The coverage
selector changes which saved evaluation is displayed. It does not retrain or
change the live policy.

The fictional assessment uses a reproducible export of the **first outer fold**
of the full-symptom logistic model. The fold number is fixed for the demo.
Preprocessing and classifier fit in the model-fit partition, the sigmoid
calibrator fits in the calibration partition, and the classification threshold
and margin fit in the policy partition. The exporter checks the workbook SHA-256,
the four partition hashes, the saved threshold and margin, and the saved
first-fold outer metrics before writing an export. The evaluated outer rows
are used solely to verify reproducibility. The displayed research results
summarize all five outer folds.

With the verified report already restored at
`runs/pcos_reliability_study/report.json`, export from the project root:

```powershell
.\.venv\Scripts\python.exe -m pcos.reliability_bundle --data data\PCOS_data_without_infertility.xlsx --study runs\pcos_reliability_study --output runs\pcos_reliability_demo
```

This creates `manifest.json` and `model.joblib` in a new private run folder.
The manifest records the matching report and bundle hashes, runtime versions,
and two fictional inputs. Re-export into a new folder for a repeatability
check. Move or copy the report and export only through a trusted channel.
Never load a third-party Joblib file. The API trusts local operator-controlled
files, and the hashes check compatibility and integrity.

Launch FastAPI and Vite as above. Choose **Reliability assessment** and run
the classification and abstention examples. The browser sends only the
selected example ID. The server applies the saved pipeline and policy on
each request. Editable inputs and personal probabilities are outside the
scope of this demo. A missing, mismatched, or incompatible export disables
live reliability decisions and keeps the original assessment available.
Set `PCOS_RELIABILITY_STUDY_DIR` and `PCOS_RELIABILITY_BUNDLE_DIR` to use
other trusted local paths. This analysis has no independent validation
or clinical diagnostic role. [Reliability study](reliability-study.md)

## Premium guest workspace

The root route opens the welcome page. **Explore Qureva AI** opens the command
center and **View Research** opens the research views. Sign-in and sign-up
are previews with disabled fields. Guest mode provides the same research
features without credentials. The preferences page stores only compact
layout and reduced-motion choices in the browser.

The React design is shared across `web/src/style.css`, `web/src/premium.css`,
and `web/src/ui.tsx`. Welcome and account views live in `welcome.tsx`.
Display preferences live in `preferences.tsx`. Research charts load on
demand. The welcome illustration is decorative and does not depict data
or a patient's case.

The research dashboard's **Classical optimization** tab uses the optional
`runs/pcos_classical_study/report.json`. The additive endpoint
`GET /api/research/classical` returns only model metrics, aggregate feature
importance, confusion matrices, and timing summaries. It excludes row
hashes, recommendations and model artifacts. If the report is missing,
the tab explains how to restore it. The reliability example catalog also
includes its existing policy schema as an optional display field.

### Exact Windows commands

Run these commands from the checkout root with Python 3.12 and Node.js 22+
installed. Restore the trusted run folders listed above before the full demo.

```powershell
git fetch origin
git switch feature/qureva-premium-ui
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
.\.venv\Scripts\python.exe -m uvicorn pcos.api:app --host 127.0.0.1 --port 8765
```

In another PowerShell window from the checkout root:

```powershell
cd web
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). For the review build use
`npm run build` and `npm run preview` while the API stays running. Run
`npm run test:e2e` with the complete trusted artifact set and both servers
running. To use the Streamlit fallback from the repository root, run
` .\.venv\Scripts\python.exe -m streamlit run app.py `.

## Final UI review branch

`review/qureva-ui-polish` starts from the delivered premium UI commit
`81a3eae`. The review adjusts React and CSS only. The API, verified
reliability export, workbook, saved models, and evaluation reports are unchanged.

- Results place actions before the detailed evidence. Returning to the
  assessment restores the previous fictional inputs in memory. Starting
  another example opens a fresh assessment.
- The reliability decision appears directly under its Run control. The
  fictional inputs can be expanded, and full-coverage metrics and retained
  metrics have separate panels.
- The mobile drawer confines keyboard focus while open. Escape returns
  focus to the menu button. Assessment navigation focuses the new step,
  and circuit gates can be inspected by keyboard.

On Windows, from the repository root with the verified local run folders
and the previously installed dependencies:

```powershell
git fetch origin
git switch chore/qureva-mini-project-branding
.\.venv\Scripts\python.exe -m uvicorn pcos.api:app --host 127.0.0.1 --port 8765
```

From a second PowerShell window at the repository root:

```powershell
cd web
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). For a production review,
run `npm run build` and `npm run preview` instead of the dev command. The
browser tests use Chromium and cover keyboard and scripted touchscreen-width
flows. A comprehensive assistive-technology or cross-browser audit remains
outside this review.
