# Qureva AI web demonstration

Qureva AI is a CSE Mini-Project for PMOS (formerly PCOS) research using the
original PCOS dataset. PMOS expands to Polyendocrine Metabolic Ovarian Syndrome.
The assessment operates on fictional examples, and the research views show
aggregated evidence from a previously studied workbook.

## Terminology verification

The project owner supplied the new name, May 12, 2026 announcement date and
Endocrine Society and ASRM links for this update. The Cloud environment blocked
access to both source websites during implementation, so their contents and
the date were not independently verified in this workspace. The README links
to both supplied sources. [Terminology and research provenance](../README.md#terminology-and-research-provenance)

Current navigation and disease descriptions use PMOS. Saved model outputs and
historical dataset labels retain PCOS, with explanations beside the results.
The existing Python modules, API endpoints and schemas, target column,
experiment identifiers, environment variables and artifact paths keep their
original names. The naming update changes no model predictions, metrics,
diagnostic criteria or claims of clinical validity.

## Windows setup

Install Python 3.12 and Node.js 22 or later. Open PowerShell at the repository
root and use the [Windows commands](#exact-windows-commands)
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
| `runs/pcos_classical_study/report.json` | Classical optimization |
| `runs/pcos_reliability_study/report.json` | Aggregate reliability findings |
| `runs/pcos_reliability_demo/` | Saved reliability model and manifest for fictional examples |

The raw workbook is unnecessary for the demo. All run directories remain
excluded from Git. Restore the files locally or copy them privately from your
existing workspace. Loading an untrusted Joblib bundle can run Python code.
The environment variables `PCOS_RUN_DIR`, `PCOS_STUDY_DIR`, `PCOS_QAMO_DIR`,
and `PCOS_QAMO_REPEATED_DIR` can point the API to other trusted directories.
Artifact names are resolved through the saved benchmark catalog. The API
returns summaries rather than raw model files, row-level labels, or predictions
from the original reports. Unsaved results stay in browser memory and clear on
reload or account change. Signed-in users can save fictional results to an
owner-scoped table in the local account database. That database is separate
from the research artifacts. [Assessment history](assessment-history.md)

The assessment checks supplied measurements against the selected model’s
schema and saved training bounds before inference. Use the pulse and BMI
examples for a guided demonstration of warnings and blocked entries.
[Input safety guide](input-safety.md) · [Complete field audit](input-field-audit.md)

## Accounts and guest access

**Explore Qureva AI** and **Continue as Guest** open the research workspace
without an account. Guests can use the saved models and reports. A separate
**My Assessments** view lets signed-in users reopen or permanently delete
demos they chose to save. Enter invented measurements only. Compact layout
and reduced motion remain browser preferences.

1. Choose **Sign in → Create account**. Use a display name or alias of 1–60
   characters, a valid email format and a password of 12–128 characters.
   Confirm the password. Registration signs you in. The local project uses
   the email as a case-insensitive identifier and sends no verification email.
2. Open **Profile** in the sidebar, refresh, and check your display name and
   email. On a small screen, use the menu at the top left.
3. Use **Change password** with the current password and a different new
   password. The server revokes all previous sessions and signs this browser
   in again. A second browser must sign in with the new password.
4. Choose **Sign out**. Reopening **Profile** now shows the guest view.
   The project has no email reset or account recovery service.

### Account data and security

FastAPI uses SQLAlchemy with SQLite. Tables are created on first use at
`%USERPROFILE%\.qureva\auth.sqlite3` on Windows. Set `QUREVA_AUTH_DB` to
a private file path before starting the API to use another store. Keep the
database and its journal outside the frontend, Git, and the saved run folders.
Passwords are stored as salted Argon2id hashes. The database also holds
temporary rate-limit counters and digests of random 256-bit session tokens.

The React app uses same-origin `/api/auth` requests. Signup and login require
JSON and a custom header. FastAPI checks the browser origin and fetch metadata.
Password changes and authenticated logout also require a session-bound CSRF
value kept in React memory. The session ID travels in an HttpOnly, SameSite=Strict
cookie. No credentials or tokens go into localStorage. Responses disable caching.
History writes use the same checks and the CSRF value. History stores an
authenticated owner ID with each snapshot. Profile data and session secrets
stay in their own tables. [History schema and restrictions](assessment-history.md)
Sessions expire eight hours after issue. Sign-out invalidates the server record.
Login and password-change attempts have separate five-minute limits of five
per account and thirty per client address. A successful check resets the
account counter. Signup allows ten attempts per address in five minutes.

Use the same hostname throughout a local session. The loopback HTTP cookie
is scoped to `/api/auth`. For HTTPS, the host-only cookie uses the `__Host-`
prefix, `Secure` and path `/`. Remote HTTP cannot be used for accounts.
When deploying behind a TLS proxy, serve the UI and API on the same origin,
preserve the public Host and forward the HTTPS scheme from a trusted proxy.
The local commands below disable forwarded headers for direct loopback use.
The Streamlit fallback has its own interface and does not use web accounts.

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
  `pcos/local_explanation.py` explains eligible Logistic Regression results.
- `pcos/auth.py` handles signup, login, session lookup, profile, password
  changes and logout. `pcos/auth_store.py` defines the SQLAlchemy schema.
  `web/src/auth.ts` and `web/src/account.tsx` connect the React account screens.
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
run `npm run build`, then `npx playwright install chromium` and `npm run test:e2e`.
Playwright starts its own preview and API with a temporary SQLite database.
Use the Streamlit fallback with
` .\.venv\Scripts\python.exe -m streamlit run app.py ` from the repository root.

The analysis is retrospective and exploratory. The interface does not present
calibrated probabilities, individual causal explanations, or physical quantum
execution. Local simulation timings do not establish hardware acceleration.

## Individual Logistic Regression explanations

Run a fictional assessment with a saved Logistic Regression model and open
**Why this prediction?** on the results page. The chart ranks the largest
signed contributions by magnitude. **Model-wide influential features** still
shows the separate permutation-importance summary from the benchmark.

The reference is the saved pipeline's fitted imputation values. To construct
it, pass a blank row through the fitted feature selector, imputation, scaling
and encoding. This uses the training median for each numerical input and the
training mode for each categorical input. The reference is a mathematical
comparison point made from per-field statistics, with no patient represented.

Let `z` and `z0` be the transformed fictional input and reference. The
contribution of transformed column (j) is `coef[j] * (z[j] - z0[j])`. The
backend sums every one-hot column for a categorical field into a single
contribution. The reference score includes the intercept. Adding all the
contributions to that score recovers the model's raw `decision_function` score
up to floating-point precision. A positive contribution raises the raw score
for the historical positive class, and a negative contribution lowers it.
An omitted input uses the fitted imputation value and contributes zero.

The contributions measure log-odds before calibration. Correlated inputs,
feature selection, and the chosen reference affect the explanation.
Contributions describe the saved model and cannot establish medical causes
or diagnose PMOS. Unsupported model and preprocessing types show that
individual contributions are unavailable.

The React app requests `"explain": true` in the existing prediction and
reliability POST bodies. Successful classified results may include
`local_explanation` with the reference score, raw score and all contributions.
For the reliability demo, the explanation is for the underlying fitted
Logistic Regression. The saved calibration, threshold and uncertainty margin
still determine the outcome. Abstention shows the policy reason without a
class explanation. Saved assessment snapshots retain their original schema
and reopen without rerunning the model. Explanations are computed for live
results using the existing model bundles and require no training.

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

## Qureva AI 4.0 guest workspace

The root route opens the welcome page. **Explore Qureva AI** opens the command
center and **View research** opens the research views. Guest mode provides
the same research features without credentials. [Review the account flow](#accounts-and-guest-access).

### Reviewing the experience

- Drag the woven sculpture to rotate it. The two controls pause or resume
  motion and reset the orientation. The artwork is abstract. It illustrates
  the two research approaches without representing anatomy or patient data.
  The browser loads Three.js on demand when WebGL 2 is available. Reduced
  motion and browsers without WebGL use a still of the same sculpture.
- In **Command center**, point at a fold or select it with the keyboard
  to inspect the three saved balanced accuracies. **Mean** restores the
  five-fold summary. **Full-workbook follow-up** opens the paired results.
- In **Circuit explorer**, choose the study feature budget or a saved QSVC.
  Switch between **3D** and **2D**. Drag the 3D background to change the
  angle, use the rotation and zoom controls, and select the percentage
  button to reset the view. Scroll to reach additional gates. Each gate
  is a keyboard button. The arrows beside the gate count step through the
  original sequence. The labels and parameters come from the Qiskit API.
  The CSS 3D and flat layouts share one set of controls. They reserve room
  for connectors, so the visual column count may exceed the reported depth.
  Inspecting a gate only changes the view.
- In **PMOS assessment**, select a symptom model and choose **Try a fictional
  example**. Review the fields, run the saved model and inspect the result.
  Use **Return to assessment** to edit those inputs. In **Reliability
  assessment**, run both fixed examples and compare the outcomes with
  the separate study metrics. These examples are for research and education.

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
git switch feature/qureva-assessment-history
if (-not (Test-Path .\.venv\Scripts\python.exe)) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
.\.venv\Scripts\python.exe -m uvicorn pcos.api:app --host 127.0.0.1 --port 8765 --no-proxy-headers
```

Start Vite from a second PowerShell window at the checkout root.

```powershell
Set-Location web
npm ci
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). For a production review,
stop Vite with Ctrl+C, run `npm run build` and then `npm run preview` from
`web`. Open [http://127.0.0.1:4173](http://127.0.0.1:4173). Keep FastAPI
running for both modes.

### Automated verification on Windows

From the checkout root in a separate PowerShell window, use the same environment.
The optional classical-study tests also require the packages in
`requirements-classical.txt`. The full browser suite reads the saved research
reports and models. The account tests
create fictional users in temporary databases. Playwright starts a dedicated
API on port 8766 and a preview on port 4174, leaving the development servers
and account database alone. Keep both test ports free.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-classical.txt
.\.venv\Scripts\python.exe -m pytest -q
Set-Location web
npm run build
npx playwright install chromium
npm run test:e2e
```

If using a virtual environment outside the project, set `QUREVA_PYTHON` to
its Python executable before running the browser tests. To run just the
account checks, use `python -m pytest -q tests/test_auth.py` from the root
with the environment activated and `npm run test:e2e -- e2e/auth.spec.ts`
from `web` after building.

The Streamlit fallback runs from the repository root with
` .\.venv\Scripts\python.exe -m streamlit run app.py `.
