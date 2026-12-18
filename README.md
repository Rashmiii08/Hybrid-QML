# Hybrid Quantum Machine Learning Platform for Early Disease Detection

**Qureva AI · CSE Mini-Project · PMOS (formerly PCOS) case study**

An undergraduate research platform for PMOS (formerly PCOS) research using the original PCOS dataset. Compare classical models and a Qiskit fidelity-kernel QSVC on small feature budgets. The saved models classify historical PCOS labels. Prospective early detection and clinical use require independent validation.

## Terminology and research provenance

Qureva AI uses **Polyendocrine Metabolic Ovarian Syndrome (PMOS)**, formerly
**Polycystic Ovary Syndrome (PCOS)**. The terminology announcement dated
May 12, 2026 describes the condition's endocrine, metabolic and ovarian
characteristics more fully. The name refers to the same condition and does
not establish new diagnostic criteria or clinical validation of this project.
[Endocrine Society announcement](https://www.endocrine.org/news-and-advocacy/news-room/2026/pcos-name-change) · [ASRM explanation](https://www.asrm.org/news-and-events/asrm-news/latest-news/may-27-2026-pcos-is-now-pmos-understanding-the-name-change/)

The interface uses PMOS for current descriptions. PCOS remains in historical
dataset references, model class labels, published study names and experiment
records. The models use the original PCOS-labeled workbook. This terminology
update adds no newly collected dataset and requires no retraining. The Python
package, target column, artifact paths and API contracts keep their existing
names. [Implementation and source-verification note](docs/qureva-web.md#terminology-verification)

## Project objectives

The project investigates biomedical preprocessing, classical and quantum learning, comparative evaluation, and explainable predictions.

1. **Develop a Hybrid Quantum-Classical ML Platform** — Combine classical machine learning with quantum-enhanced models for early disease-risk prediction.
2. **Preprocess and Optimize Biomedical Data** — Perform data preprocessing, feature selection and dimensionality reduction to prepare data for quantum models.
3. **Compare Classical and Quantum Approaches** — Benchmark quantum-enhanced models against classical ML using accuracy, sensitivity, specificity and computational efficiency.
4. **Provide Explainable Predictions** — Generate interpretable predictions and design the platform for use with quantum simulators and near-term quantum hardware.

## Setup

Use Python 3.12. Direct dependency versions are pinned in [requirements.txt](requirements.txt). From the checkout root:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux, use `python3.12 -m venv .venv` and substitute `.venv/bin/python` for `.venv\Scripts\python.exe`.

### Start the final demo on Windows

Copy the verified run folders into the checkout as shown in the
[demo guide](docs/demo.md). Then run from the project root:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8581
```

Open [http://localhost:8581](http://localhost:8581). The demo reads existing
models and reports. Use the built-in fictional symptom example on the
Prediction page. The workbook is needed for reproduction, while the demo
needs only the saved artifacts.

**Final full-workbook results.** Mean balanced accuracy was **80.77%** for
original adaptive QAMO-FS, **81.17%** for repeated-inner QAMO-FS, and **81.69%**
for four-feature ANOVA QSVC. Repeated validation gained **0.40 percentage
points** on average, with mixed fold results and approximately four times
the mean search time. The results are exploratory.
[Paired fold results](docs/qamo-repeated-cv.md#verified-full-workbook-results)

### Acquire the dataset

Sign in to [Kaggle's Kottarathil PCOS dataset page](https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos), review its current license and usage terms, and download through Kaggle's download flow if those terms allow your use. The workbook used for the recorded experiment was supplied by the project owner. Its contents were inspected locally. Confirm the dataset's current usage terms before redistributing it. The original data is kept local and excluded from Git.

Place the patient-level clinical workbook (commonly named `PCOS_data_without_infertility.xlsx`) under `data/`. A CSV export of the same worksheet is also accepted. For Excel, the loader scans sheet headers for the target `PCOS (Y/N)`. Pass `--sheet "sheet name"` if several sheets match. The training pipeline uses one worksheet and does not join secondary files. The loader validates labels and records observed counts, columns, types, missing cells, exclusions, duplicates, IQR outlier flags, and correlations. The cited reference counts of 541 records, 177 positives, and 364 negatives are expectations to check against the actual file.

### Recreate missing artifacts and run tests

```powershell
.venv\Scripts\python.exe -m pcos.train --data data/PCOS_data_without_infertility.xlsx --output runs/pcos
.venv\Scripts\python.exe -m streamlit run app.py
.venv\Scripts\python.exe -m pytest -q
```

The output directory must be new. Use a separate run directory for every rerun. To browse a different run, set `$env:PCOS_RUN_DIR = "runs/your-run"` in PowerShell or export `PCOS_RUN_DIR` in Bash before launching Streamlit. Use `--qubits 2 --quantum-train 48 --quantum-test 16` for a quicker experiment. Quantum experiments report runtime failures and return a nonzero status while preserving completed results.

Each run writes `report.json` and fitted Joblib bundles. Keep the run directory private because it contains held-out labels and fitted artifacts. Load only artifacts created locally by this project. Joblib can execute code while loading. Streamlit reads saved results and performs inference on demand. It can start before training and shows a setup message while artifacts are missing.

See [research methodology and viva](docs/research.md) for the design, metrics, architecture, and reproduction details. Automated tests use generated fixtures solely to verify software. See [real-data results](docs/results.md) for held-out scores from the supplied workbook.

The fictional assessment checks units, consistency and saved model bounds
before inference. [Input safety guide and pulse walkthrough](docs/input-safety.md)
· [Audit of all 36 model inputs](docs/input-field-audit.md)

### Run the exploratory QSVC study

From the checkout root, with the workbook and virtual environment set up as above:

```powershell
.\.venv\Scripts\python.exe -m pcos.train --qsvc-study --data data/PCOS_data_without_infertility.xlsx --sheet Full_new --output runs/pcos_qsvc_study
```

This command runs only the matched symptom study and writes a separate
`report.json`. Reuse of an existing output directory is rejected. For a quick
development run, add `--study-sizes 96 --qubits 2 --study-repeats 1` and use a
different output directory. After a successful run, open **Research Insights →
Exploratory QSVC learning curves**. If using a custom output directory, set
`$env:PCOS_STUDY_DIR` before starting Streamlit. The study uses a previously
inspected test partition and is labeled exploratory.

### Run the QAMO-FS experiment

From the project root in PowerShell, use the existing environment and workbook:

```powershell
.\.venv\Scripts\python.exe -m pcos.qamo --data data/PCOS_data_without_infertility.xlsx --sheet Full_new --output runs/pcos_qamo_fs
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open **Research Insights → QAMO-FS feature selection study**. Use a new output
directory on rerun and set `$env:PCOS_QAMO_DIR` to that directory before launching
Streamlit. For a quick run, add `--records 48 --outer-folds 2 --budgets 2` and
use a separate output directory. The command produces an aggregate report and
leaves the original trained models available for the Prediction page.
[Method and results](docs/qamo-fs.md)

### Run the controlled repeated-inner QAMO-FS study

From the project root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pcos.qamo_repeated --data data/PCOS_data_without_infertility.xlsx --sheet Full_new --output runs/pcos_qamo_repeated_cv
.\.venv\Scripts\python.exe -m streamlit run app.py
```

This uses all 541 records and five fixed outer folds. For a small correctness
check, add `--smoke` and use another output directory. Use `--jobs 2` or more
to run independent outer folds in parallel if your laptop has spare cores.
An existing output directory is rejected. The new report is exploratory and
the previous reports are kept separately.
[Protocol and comparisons](docs/qamo-repeated-cv.md)

## Qureva AI web demonstration

Qureva AI is an alternative browser interface for the same saved PCOS research
artifacts. The existing Streamlit commands still work. This is an educational
research prototype for fictional examples.

**Guest access** opens the full PMOS research workspace. For an optional local
account, choose **Sign in → Create account**. Open **Profile** to view the
display name and email, change the password or sign out. Choose
**Save Demo Assessment** to keep an exact fictional result in **My Assessments**
across sessions. [Assessment storage and API](docs/assessment-history.md)
· [Account storage and session behavior](docs/qureva-web.md#accounts-and-guest-access)

Use Python 3.12 and Node.js 22 or later. Restore the trusted run folders
described in [the web demo guide](docs/qureva-web.md). Install the additional
Python packages and start the API from the project root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
.\.venv\Scripts\python.exe -m uvicorn pcos.api:app --host 127.0.0.1 --port 8765 --no-proxy-headers
```

In a second PowerShell window at the project root:

```powershell
cd web
npm ci
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173) on the same machine.
[Architecture, verification, and demonstration steps](docs/qureva-web.md)

The Render deployment branch provides a same-origin Docker image and
guest-only hosting with private artifact loading. [Render setup and verification](docs/render-deployment.md)

## Classical optimization study

The separate classical study compares eight model families on identical
nested validation folds. It saves reports, figures, and trusted local demo
bundles in `runs/pcos_classical_study`.
[Protocol, findings, and Windows commands](docs/classical-study.md)
