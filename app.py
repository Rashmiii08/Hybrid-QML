"""Streamlit research dashboard for locally generated PCOS experiments."""
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from pcos.data import CATEGORY_VALUES
from pcos.predict import load_model, load_report, predict

TITLE = "Hybrid Quantum Machine Learning Platform for Early Disease Detection"
PAGES = ("Overview", "Dataset Explorer", "PCOS Prediction", "Model Comparison",
         "Explainable AI", "Research Insights")
COLORS = ["#087F78", "#183552", "#426C91", "#7E5495", "#8A6227"]
MODEL_COLORS = dict(zip(
    ("QSVC", "Matched RBF SVM", "SVM", "Logistic Regression", "Random Forest"), COLORS,
))
PERFORMANCE_METRICS = ("accuracy", "sensitivity", "specificity", "f1")
COHORTS = {"classical": "Full holdout", "matched": "Matched quantum subset"}
METRICS = {
    "accuracy": "Accuracy", "sensitivity": "Sensitivity", "specificity": "Specificity",
    "precision": "Precision", "f1": "F1 score", "roc_auc": "ROC AUC",
}
SCENARIOS = {
    "symptoms": "Symptom and demographic",
    "clinical": "Clinical and laboratory (excluding AMH and ultrasound)",
    "diagnostic_assisted": "Diagnostic-assisted (including AMH and ultrasound)",
}
RUN = Path(os.environ.get("PCOS_RUN_DIR", "runs/pcos"))
QAMO = Path(os.environ.get("PCOS_QAMO_DIR", "runs/pcos_qamo_fs"))
QAMO_REPEATED = Path(os.environ.get("PCOS_QAMO_REPEATED_DIR", "runs/pcos_qamo_repeated_cv"))
STUDY = Path(os.environ.get("PCOS_STUDY_DIR", "runs/pcos_qsvc_study"))
st.set_page_config(page_title="Qureva AI · PMOS Research", layout="wide")
st.markdown("""
<style>
.block-container {max-width: 1216px; padding-top: 3rem; padding-bottom: 3rem;}
[data-testid="stSidebar"] {background:#e9f2f4; border-right:1px solid #d7e5eb;}
[data-testid="stMetric"] {background:#fff; border:1px solid #d7e5eb;
  border-top:3px solid #087f78; border-radius:12px; padding:.75rem 1rem;
  box-shadow:0 3px 10px #14243e08;}
[data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:14px;}
[data-testid="stPlotlyChart"] {background:#fff; border:1px solid #d7e5eb;
  border-radius:14px; overflow:hidden;}
.hero {background:#14243e; color:#f8faff; border-radius:20px; padding:2rem 2.3rem;
  margin-bottom:1.4rem;}
.hero h1 {font-size:clamp(1.7rem,4vw,3rem); color:#fff; line-height:1.13; margin:0;}
.hero p {color:#bde8e4; margin:1rem 0 0;}
.hero .eyebrow {color:#9be1da; font-weight:700; letter-spacing:.09em;
  text-transform:uppercase; font-size:.8rem; margin:0 0 .65rem;}
@media (max-width: 640px) {
  .block-container {padding-top: 2rem;}
  .hero {padding: 1.2rem;}
  [data-testid="stMetric"] {padding: .55rem .7rem;}
}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def cached_report(run, modified):
    return load_report(run)


@st.cache_resource
def cached_model(run, artifact, modified):
    return load_model(run, artifact)


def chart(figure):
    figure.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#14243E", margin=dict(l=20, r=20, t=32, b=20),
        legend=dict(orientation="h", title_text="", y=1.04, yanchor="bottom"),
        separators=".,",
    )
    figure.update_xaxes(gridcolor="#e5eef2", automargin=True)
    figure.update_yaxes(gridcolor="#e5eef2", zerolinecolor="#c8dbe4", automargin=True)
    st.plotly_chart(figure, width="stretch", config={"displaylogo": False})


def run_label(row):
    return f"{row['model']} · {SCENARIOS[row['scenario']]} · {len(row['features'])} inputs · {COHORTS.get(row['cohort'], row['cohort'])}"


def overview(report, repeated):
    st.markdown(f"""
    <div class="hero"><p class="eyebrow">Qureva AI · PMOS (formerly PCOS)</p>
    <h1>{TITLE}</h1>
    <p>PMOS (formerly PCOS) research using the original PCOS dataset.</p></div>
    """, unsafe_allow_html=True)
    st.write("Compare classical classifiers and Qiskit quantum simulation across symptom and clinical feature sets.")
    st.caption("Educational research prototype. The study classifies recorded PCOS labels. Clinical use and prospective early detection require separate validation.")
    with st.expander("PMOS terminology · About the name change"):
        st.write("Polyendocrine Metabolic Ovarian Syndrome (PMOS), formerly Polycystic Ovary Syndrome (PCOS), was announced on May 12, 2026. The updated name better reflects the condition's endocrine, metabolic and ovarian characteristics. It refers to the same condition.")
        st.write("This terminology update does not establish new diagnostic criteria or clinical validation. The saved models and results use historical PCOS labels.")
        st.markdown("[Endocrine Society](https://www.endocrine.org/news-and-advocacy/news-room/2026/pcos-name-change) · [ASRM](https://www.asrm.org/news-and-events/asrm-news/latest-news/may-27-2026-pcos-is-now-pmos-understanding-the-name-change/)")
    if report:
        data, results = report["data"], report["results"]
        tiles = st.columns(4)
        tiles[0].metric("Dataset records", data["records"])
        tiles[1].metric("Candidate inputs", len(data["missing"]))
        tiles[2].metric("Model families", len({r["model"] for r in results}))
        tiles[3].metric("Completed comparisons", len(results))
    if repeated:
        repeated_highlights(repeated)
        st.caption("See Research Insights for fold scores and how the comparison was run.")
    with st.container(border=True):
        st.subheader("Research workflow")
        st.graphviz_chart("""
        digraph {
          graph [rankdir=LR, bgcolor="transparent"];
          node [shape=box, style="rounded,filled", color="#b4c5da", fillcolor="#edf0fa"];
          "PCOS data" -> "Stratified split" -> "Fold-fitted preprocessing";
          "Fold-fitted preprocessing" -> "Classical models" -> "Held-out evaluation";
          "Fold-fitted preprocessing" -> "Quantum circuit and QSVC" -> "Held-out evaluation";
        }
        """)
        st.caption("Data source: Kottarathil PCOS dataset on Kaggle.")
    if report:
        st.subheader("Matched experiment results")
        comparison(report, matched_only=True)


def explore(report):
    data = report["data"]
    st.title("Dataset Explorer")
    st.caption(f"{data['source']} · {data['sheet'] or 'CSV'} · {data['records']} retained records")
    a, b, c = st.columns(3)
    a.metric("Raw records", data["raw_records"])
    b.metric("Retained inputs", len(data["missing"]))
    c.metric("Duplicate rows removed", data["duplicate_records"])
    left, right = st.columns(2)
    with left:
        st.subheader("PCOS labels")
        counts = pd.Series(data["classes"]).rename(index={"0": "Negative", "1": "Positive"})
        chart(px.bar(counts.rename_axis("Label").reset_index(name="Records"), x="Label", y="Records", color_discrete_sequence=COLORS))
    with right:
        st.subheader("Missing values")
        missing = pd.Series(data["missing"]).sort_values(ascending=False)
        if missing.any():
            chart(px.bar(missing[missing > 0].head(15).sort_values().rename_axis("Input").reset_index(name="Missing cells"), x="Missing cells", y="Input", orientation="h", color_discrete_sequence=COLORS))
        else:
            st.write("All retained features have complete values.")
    st.subheader("Numeric feature correlations")
    correlations = pd.DataFrame(data["correlation"], dtype=float)
    if correlations.empty:
        st.info("The retained inputs are coded categories.")
    else:
        features = st.multiselect("Features to visualize", correlations.columns.tolist(), default=correlations.columns[:8].tolist())
        if features:
            chart(px.imshow(correlations.loc[features, features], zmin=-1, zmax=1, color_continuous_scale="RdBu_r"))
    result = st.selectbox("Show inputs selected for", report["results"], format_func=run_label) if report["results"] else None
    if result:
        st.write(", ".join(result["features"]))
    st.subheader("Input guide and quality flags")
    st.dataframe(pd.DataFrame([
        {"Input": name, "Interpretation": "Coded category" if name in CATEGORY_VALUES else "Numeric measurement in source units",
         "Missing": missing_count, "IQR flags": data["outliers"].get(name)}
        for name, missing_count in data["missing"].items()
    ]), hide_index=True, width="stretch")
    st.caption("IQR flags are descriptive. Measurements were retained for model fitting.")


def model_performance(row, results):
    with st.container(border=True):
        st.subheader("Model Performance")
        st.caption(run_label(row))
        for column, metric in zip(st.columns(4), PERFORMANCE_METRICS):
            value = row["metrics"][metric]
            column.metric(METRICS[metric], f"{value:.3f}" if metric == "f1" else f"{value:.1%}")
        train, test = st.columns(2)
        train.metric("Training records", f"{row['train_count']:,}")
        test.metric("Test records", f"{row['test_count']:,}")
        st.caption("Scores measure performance on held-out records from the saved experiment.")
        if row["cohort"] == "matched":
            st.info("Matched subset experiment. See Model Comparison → Matched quantum subset for the SVM and QSVC results on shared samples and inputs.")
        elif row["scenario"] == "diagnostic_assisted":
            st.info("Full holdout with diagnostic inputs. AMH and ultrasound measurements are eligible features in this experiment.")

        benchmarks = [
            result for result in results
            if result["scenario"] == "diagnostic_assisted" and result["cohort"] == "classical"
        ]
        if benchmarks:
            best_accuracy = max(result["metrics"]["accuracy"] for result in benchmarks)
            leaders = [
                f"{result['model']} ({len(result['features'])} inputs)"
                for result in benchmarks if result["metrics"]["accuracy"] == best_accuracy
            ]
            st.caption(
                f"Diagnostic-assisted classical benchmark · {best_accuracy:.1%} accuracy "
                f"on the full holdout · {', '.join(leaders)}. "
                "The matched SVM and QSVC runs use a smaller cohort."
            )


def matched_pairs(rows):
    pairs = []
    for svm in rows:
        if svm["model"] != "Matched RBF SVM":
            continue
        for qsvc in rows:
            if (
                qsvc["model"] == "QSVC"
                and qsvc["budget"] == svm["budget"]
                and qsvc["features"] == svm["features"]
                and qsvc["train_count"] == svm["train_count"]
                and qsvc["test_count"] == svm["test_count"]
                and qsvc["predictions"]["actual"] == svm["predictions"]["actual"]
            ):
                pairs.append((svm, qsvc))
                break
    return pairs


INPUT_LABELS = {
    "Age (yrs)": "Age (years)", "Weight (Kg)": "Weight (kg)", "Height(Cm)": "Height (cm)",
    "BMI": "Body mass index (kg/m²)", "Cycle(R/I)": "Menstrual cycle regularity",
    "Cycle length(days)": "Cycle length (days, as coded in the dataset)",
    "hair growth(Y/N)": "Excess hair growth", "Pimples(Y/N)": "Acne",
    "Fast food (Y/N)": "Fast food consumption", "Reg.Exercise(Y/N)": "Regular exercise",
    "AMH(ng/mL)": "Anti-Müllerian hormone (ng/mL)",
    "Follicle No. (L)": "Left ovary follicle count", "Follicle No. (R)": "Right ovary follicle count",
    "Avg. F size (L) (mm)": "Average left follicle size (mm)",
    "Avg. F size (R) (mm)": "Average right follicle size (mm)",
    "Endometrium (mm)": "Endometrial thickness (mm)",
    "BP _Systolic (mmHg)": "Systolic blood pressure (mmHg)",
    "BP _Diastolic (mmHg)": "Diastolic blood pressure (mmHg)",
}
DEMO_SYMPTOMS = {
    "Age (yrs)": 26., "Weight (Kg)": 64., "Height(Cm)": 162., "BMI": 24.4,
    "Cycle(R/I)": 4, "Cycle length(days)": None, "Weight gain(Y/N)": 0,
    "hair growth(Y/N)": 1, "Skin darkening (Y/N)": 0, "Hair loss(Y/N)": 0,
    "Pimples(Y/N)": 1, "Fast food (Y/N)": 0, "Reg.Exercise(Y/N)": 1,
}


def input_label(name):
    return INPUT_LABELS.get(name, name.replace("(Y/N)", "").strip())


def prediction(report):
    st.title("PMOS Prediction")
    st.caption("Research demonstration only. Use fictional inputs and omit personal identifiers. Results cannot confirm or rule out PMOS. Saved model outputs retain historical PCOS labels.")
    rows = {r["artifact"]: r for r in report["results"]}
    if not rows:
        st.info("Train a model to explore experimental predictions.")
        return
    chosen = st.selectbox("Trained experiment", list(rows), format_func=lambda value: run_label(rows[value]))
    row = rows[chosen]
    model_performance(row, rows.values())
    try:
        bundle = cached_model(str(RUN.resolve()), chosen, (RUN / chosen).stat().st_mtime_ns)
    except FileNotFoundError:
        st.error(f"Saved model missing. Restore {chosen} alongside report.json in {RUN}.")
        return
    except Exception:
        st.error("The saved model could not be opened. Check that the artifact came from this project and that the installed versions match requirements.txt.")
        return
    st.subheader("Model inputs")
    st.caption(f"{row['model']} · {SCENARIOS[row['scenario']]}")
    st.write(", ".join(input_label(name) for name in bundle["features"]))
    demo = st.checkbox("Fill a fictional symptom example") if row["scenario"] == "symptoms" else False
    st.caption("Leave unknown fields blank. The model uses training-derived imputation. At least one input is required.")
    inputs = {}
    with st.form(f"prediction-{chosen}-{demo}"):
        columns = st.columns(2)
        for i, feature in enumerate(bundle["features"]):
            default = DEMO_SYMPTOMS.get(feature) if demo else None
            with columns[i % 2]:
                if feature in CATEGORY_VALUES:
                    names = {0: "No", 1: "Yes"} if "(Y/N)" in feature else {}
                    if feature == "Cycle(R/I)":
                        names = {2: "Regular (2)", 4: "Irregular (4)"}
                    inputs[feature] = st.selectbox(
                        input_label(feature), [None, *CATEGORY_VALUES[feature]],
                        index=[None, *CATEGORY_VALUES[feature]].index(default),
                        format_func=lambda value, names=names: "Unknown" if value is None else names.get(value, str(value)),
                    )
                else:
                    bounds = bundle["observed_range"][feature]
                    help_text = f"Training data range {bounds[0]:.3g}–{bounds[1]:.3g}." if bounds else None
                    inputs[feature] = st.number_input(input_label(feature), min_value=0., value=default, help=help_text)
        submitted = st.form_submit_button("Run experimental prediction", type="primary")
    importance = sorted(
        (item for item in row.get("importance", []) if item["mean"] > 0),
        key=lambda item: item["mean"], reverse=True,
    )
    if importance:
        with st.expander("Which inputs influenced this model?"):
            st.write(", ".join(input_label(item["feature"]) for item in importance[:3]))
            st.caption("These were the inputs whose shuffling reduced validation performance most for this experiment. They describe overall model behavior. They do not explain an individual prediction or imply a cause.")
    if submitted:
        try:
            with st.spinner("Evaluating the saved model…"):
                label = predict(bundle, inputs)
        except ValueError as exc:
            st.error(str(exc))
        except Exception:
            st.error("Prediction failed. Check that the model and report came from the same saved run.")
        else:
            st.success(f"Experimental model output: {'PCOS-positive' if label else 'PCOS-negative'}")
            st.caption("Experimental classification of a fictional example using the historical PCOS label. The output cannot confirm or rule out PMOS. Unknown values use training-derived imputation.")
            outside = [
                name for name, value in inputs.items()
                if value is not None and (bounds := bundle["observed_range"][name])
                and not bounds[0] <= value <= bounds[1]
            ]
            if outside:
                st.warning("Outside the observed training range: " + ", ".join(outside))


def comparison(report, matched_only=False):
    scenarios = [name for name in SCENARIOS if any(r["scenario"] == name for r in report["results"])]
    if not scenarios:
        st.info("No experiments completed.")
        return
    scenario = st.radio("Feature availability", scenarios, format_func=SCENARIOS.get)
    cohort = "matched" if matched_only else st.radio(
        "Evaluation cohort", ["classical", "matched"], horizontal=True,
        format_func=COHORTS.get,
    )
    rows = [r for r in report["results"] if r["scenario"] == scenario and r["cohort"] == cohort]
    if not rows:
        st.info("This evaluation group has no completed runs.")
        return
    pairs = []
    if cohort == "matched":
        st.subheader("Classical RBF SVM vs. Quantum QSVC")
        pairs = matched_pairs(rows)
        if not pairs:
            st.info("No complete SVM–QSVC pairs are available for this scenario.")
        else:
            st.caption("Within each feature budget, the paired models use the same training and test records, features, and preprocessing.")
            st.dataframe(pd.DataFrame([
                {"Inputs": len(svm["features"]), "Shared features": ", ".join(svm["features"]),
                 "Train records": svm["train_count"], "Test records": svm["test_count"]}
                for svm, _ in pairs
            ]), hide_index=True, width="stretch")
    elif scenario == "diagnostic_assisted":
        st.caption("Full-holdout classical benchmarks with AMH and ultrasound eligible as inputs. Use the matched quantum subset for a direct SVM–QSVC comparison.")
    frame = pd.DataFrame([
        {"Model": r["model"], "Inputs": len(r["features"]), **{v: r["metrics"][k] for k, v in METRICS.items()},
         "Train rows": r["train_count"], "Test rows": r["test_count"],
         "Fit (s)": r["train_seconds"], "Predict (s)": r["inference_seconds"],
         "Search (s)": r["search_seconds"],
         "CV mean": r["cv_mean"], "CV SD": r["cv_std"]}
        for r in rows
    ])
    metric = st.selectbox("Chart metric", list(METRICS.values()) + ["Fit (s)", "Predict (s)", "Search (s)"])
    frame["Feature budget"] = frame["Inputs"].astype(str)
    if cohort == "classical" or pairs:
        paired_artifacts = {row["artifact"] for pair in pairs for row in pair}
        chart_frame = frame if cohort == "classical" else frame.loc[
            [row["artifact"] in paired_artifacts for row in rows]
        ]
        figure = px.bar(
            chart_frame, x="Feature budget", y=metric, color="Model", barmode="group",
            color_discrete_map=MODEL_COLORS, hover_data=["Train rows", "Test rows"],
            category_orders={"Feature budget": sorted(chart_frame["Feature budget"].unique(), key=int)},
        )
        if metric in METRICS.values():
            figure.update_yaxes(range=[0, 1], tickformat=".2f" if metric == "F1 score" else ".0%")
        chart(figure)
    st.dataframe(frame.drop(columns="Feature budget"), hide_index=True, width="stretch")
    st.caption("Sensitivity measures correctly classified positives. Specificity measures correctly classified negatives. Fit time measures the final refit, prediction time covers one test batch, and search time includes cross-validation and refit.")
    if not matched_only:
        row = st.selectbox("Confusion matrix experiment", rows, format_func=run_label)
        chart(px.imshow(row["metrics"]["confusion_matrix"], x=["Negative", "Positive"], y=["Negative", "Positive"],
                        text_auto=True, labels={"x": "Predicted", "y": "Observed"}, color_continuous_scale="Teal"))


def explain(report):
    st.title("Explainable AI")
    if not report["results"]:
        st.info("Run model training to generate feature importance.")
        return
    row = st.selectbox("Experiment", report["results"], format_func=run_label)
    frame = pd.DataFrame(row["importance"]).sort_values("mean")
    chart(px.bar(frame, x="mean", y="feature", error_x="std", orientation="h",
                 labels={"mean": "Balanced accuracy decrease", "feature": "Input"},
                 color_discrete_sequence=COLORS))
    st.write("Permutation importance shuffles one input at a time within the held-out cohort and measures the change in balanced accuracy. Error bars show variation across three shuffles.")
    st.caption("Correlated inputs can split importance. Negative values can occur by chance. This is a global model explanation. Causal conclusions require a different study design.")


def exploratory_study(report):
    try:
        study = read_saved_report(STUDY)
    except FileNotFoundError:
        return
    except (OSError, ValueError):
        st.warning("The exploratory QSVC study report could not be read.")
        return
    if study.get("schema") != "pcos-qsvc-study-v1" or not study.get("results"):
        return
    if report and study["dataset_sha256"] != report.get("dataset_sha256"):
        st.warning("The exploratory study and the main report were generated from different workbook files.")
        return
    st.subheader("Exploratory QSVC learning curves")
    st.caption(
        "Symptom-only experiments on nested training cohorts. Within each pair, the models "
        "share the training and test records, selected inputs, and preprocessing. "
        "The original test partition had already been inspected."
    )
    metrics = {"balanced_accuracy": "Balanced accuracy", **METRICS}
    budget = st.radio(
        "Study feature budget", sorted({row["budget"] for row in study["results"]}),
        format_func=lambda value: f"{value} inputs", horizontal=True,
    )
    metric = st.selectbox("Study chart metric", list(metrics), format_func=metrics.get)
    pairs = [row for row in study["results"] if row["budget"] == budget]
    frame = pd.DataFrame([
        {
            "Training records": pair["train_count"], "Test records": pair["test_count"],
            "Model": model["model"], **{label: model["metrics"][key] for key, label in metrics.items()},
            "CV mean": model["cv_mean"], "CV SD": model["cv_std"],
            "Fit (s)": model["train_seconds"], "Predict (s)": model["inference_seconds"],
            "Selector": pair["selector"], "Inputs": ", ".join(pair["features"]),
            "Circuit": f"ZZ · {circuit['repetitions']} reps · {circuit['entanglement']}" if (
                circuit := model["circuit"]
            ) else "RBF",
        }
        for pair in pairs for model in pair["models"]
    ])
    baseline = pd.DataFrame([
        {"Training records": pair["train_count"], "Model": "Majority class",
         metrics[metric]: pair["majority_baseline"]["metrics"][metric]}
        for pair in pairs
    ])
    figure = px.line(
        pd.concat([frame, baseline], ignore_index=True), x="Training records",
        y=metrics[metric], color="Model", markers=True,
        color_discrete_map={"QSVC": MODEL_COLORS["QSVC"], "RBF SVM": MODEL_COLORS["Matched RBF SVM"],
                            "Majority class": "#697B8B"},
    )
    figure.update_yaxes(range=[0, 1], tickformat=".2f" if metric == "f1" else ".0%")
    figure.update_xaxes(tickmode="array", tickvals=[pair["train_count"] for pair in pairs])
    chart(figure)
    st.dataframe(frame, hide_index=True, width="stretch")
    with st.expander("Training-only validation results"):
        size = st.selectbox("Study training records", [pair["train_count"] for pair in pairs])
        pair = next(row for row in pairs if row["train_count"] == size)
        st.caption(f"{pair['cv_folds']} stratified folds × {pair['cv_repeats']} repeats. "
                   "Balanced accuracy determines the settings before holdout scoring.")
        st.dataframe(pd.DataFrame([
            {"Model": row["model"], "Selector": row["selector"],
             "Parameters": str(row["parameters"]), "Circuit": str(row["circuit"] or "RBF"),
             "CV mean": row["cv_mean"], "CV SD": row["cv_std"]}
            for row in pair["validation_candidates"]
        ]), hide_index=True, width="stretch")


def qamo_study(report):
    st.subheader("QAMO-FS feature selection study")
    try:
        study = read_saved_report(QAMO)
    except FileNotFoundError:
        st.info("The QAMO-FS experiment has not been run in this workspace.")
        return
    except (OSError, ValueError):
        st.warning("The QAMO-FS experiment report could not be read.")
        return
    if study.get("schema") != "pcos-qamo-v1" or not study.get("results"):
        st.warning("The QAMO-FS report has no compatible results.")
        return
    if report and study["dataset_sha256"] != report["dataset_sha256"]:
        st.warning("The QAMO-FS report uses a different workbook from the main report.")
    st.caption(
        f"Nested cross-validation on {study['records']} symptom-only records from the existing workbook. "
        "Error bars show outer-fold standard deviations. External validation is still needed."
    )
    rows = pd.DataFrame([
        {"Model": row["model"], "Method": row["method"], "Features": row["budget"],
         "Kernel seconds": row["kernel_seconds"], "Accuracy": row["metrics"]["accuracy"],
         "Balanced accuracy": row["metrics"]["balanced_accuracy"],
         "Sensitivity": row["metrics"]["sensitivity"], "Specificity": row["metrics"]["specificity"],
         "Precision": row["metrics"]["precision"], "F1": row["metrics"]["f1"],
         "ROC AUC": row["metrics"]["roc_auc"]}
        for row in study["results"] if row["method"] != "QAMO-FS adaptive budget"
    ])
    score = st.selectbox("QAMO-FS score", ["Balanced accuracy", "Sensitivity", "Specificity",
                                         "Accuracy", "Precision", "F1", "ROC AUC"])
    means = rows.groupby(["Model", "Method", "Features"], as_index=False).agg(
        Mean=(score, "mean"), SD=(score, "std"), Kernel_seconds=("Kernel seconds", "mean"),
    )
    model = st.selectbox("QAMO-FS model", ["QSVC", "RBF SVM", "Logistic Regression", "Random Forest"])
    figure = px.line(means[means["Model"] == model], x="Features", y="Mean", color="Method",
                     error_y="SD", markers=True, labels={"Mean": score})
    figure.update_yaxes(range=[0, 1], tickformat=".0%")
    figure.update_xaxes(dtick=1)
    chart(figure)
    st.dataframe(means.rename(columns={"Mean": score, "SD": "Outer-fold SD"}), hide_index=True)
    quantum = means[means["Model"] == "QSVC"].rename(columns={"Features": "Qubits"})
    figure = px.line(quantum, x="Qubits", y="Kernel_seconds", color="Method", markers=True,
                     labels={"Kernel_seconds": "Statevector kernel time (s)"})
    figure.update_xaxes(dtick=1)
    chart(figure)
    st.caption("Kernel timings are local statevector simulation times.")
    fold = st.selectbox("Pareto frontier outer fold", study["folds"], format_func=lambda row: str(row["fold"]))
    frontier = {(row["budget"], row["recipe"], str(row["circuit"])) for row in fold["frontier"]}
    candidates = pd.DataFrame([
        {"Work proxy": row["work"], "Balanced accuracy": row["balanced_accuracy"],
         "Sensitivity": row["sensitivity"], "Stability": row["stability"],
         "Qubits": row["budget"], "Recipe": row["recipe"], "Circuit": str(row["circuit"]),
         "Candidate": "Pareto frontier" if (row["budget"], row["recipe"], str(row["circuit"])) in frontier
         else "Other candidate"}
        for row in fold["candidates"]
    ])
    chart(px.scatter(candidates, x="Work proxy", y="Balanced accuracy", color="Candidate",
                     symbol="Qubits", hover_data=["Sensitivity", "Stability", "Recipe", "Circuit"]))
    st.caption("The frontier uses inner-validation scores, feature-set stability and resource objectives. The chart shows the work and balanced-accuracy projection.")


def read_saved_report(directory):
    report = cached_report(str(directory.resolve()), (directory / "report.json").stat().st_mtime_ns)
    if not isinstance(report, dict):
        raise ValueError("A saved report must contain a JSON object.")
    return report


def repeated_report(report):
    try:
        study = read_saved_report(QAMO_REPEATED)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        st.warning("The repeated-validation report could not be read. Restore the verified report.json.")
        return None
    if (study.get("schema") != "pcos-qamo-repeated-v1" or study.get("smoke")
            or study.get("records") != 541 or len(study.get("folds", [])) != 5
            or any(len(fold.get("results", [])) != 5 for fold in study["folds"])):
        st.warning("The report is not a completed five-fold evaluation of the full workbook.")
        return None
    if report and study["dataset_sha256"] != report["dataset_sha256"]:
        st.warning("The repeated-validation report uses a different workbook from the main report.")
        return None
    return study


def repeated_highlights(study):
    folds = study["folds"]
    st.subheader("Full-workbook findings")
    columns = st.columns(3)
    for column, method, budget, label in zip(
        columns,
        ("Original adaptive QAMO-FS", "Repeated-inner adaptive QAMO-FS", "Repeated-inner ANOVA QSVC"),
        (None, None, 4),
        ("Original adaptive QAMO-FS", "Repeated-inner QAMO-FS", "Four-feature ANOVA QSVC"),
    ):
        scores = [
            row["metrics"]["balanced_accuracy"] for fold in folds for row in fold["results"]
            if row["method"] == method and (budget is None or row["budget"] == budget)
        ]
        column.metric(label, f"{sum(scores) / len(scores):.2%}")
    differences = [fold["paired_balanced_accuracy_difference"] for fold in folds]
    gain = 100 * sum(differences) / len(folds)
    original = sum(fold["original_search"]["search_seconds"] for fold in folds) / len(folds)
    repeated = sum(fold["repeated_search"]["search_seconds"] for fold in folds) / len(folds)
    wins = sum(value > 0 for value in differences)
    losses = sum(value < 0 for value in differences)
    st.caption(
        f"Mean balanced accuracy across five outer folds on the previously studied workbook. "
        f"Repeated validation changed the mean by {gain:+.2f} percentage points "
        f"({wins} folds improved, {losses} declined). Mean search time rose from "
        f"{original:.1f} to {repeated:.1f} seconds per fold on the simulation host."
    )


def repeated_cv_study(study):
    st.subheader("Repeated inner validation follow-up")
    if not study:
        st.info(f"Restore the verified report at {QAMO_REPEATED / 'report.json'} to view the full-workbook findings.")
        return
    repeated_highlights(study)
    st.caption(
        "Exploratory results on shared outer folds from the previously studied workbook. "
        "The paired difference measures repeated-inner minus original adaptive balanced accuracy."
    )
    paired = pd.DataFrame([
        {"Outer fold": fold["fold"], "Difference (pp)": 100 * fold["paired_balanced_accuracy_difference"]}
        for fold in study["folds"]
    ])
    st.metric("Mean paired difference", f"{paired['Difference (pp)'].mean():+.2f} pp")
    figure = px.bar(paired, x="Outer fold", y="Difference (pp)", color_discrete_sequence=[COLORS[0]])
    figure.update_xaxes(dtick=1)
    chart(figure)
    rows = pd.DataFrame([
        {"Outer fold": fold["fold"],
         "Method": f"{row['method']} ({row['budget']} features)" if row["method"] == "Repeated-inner ANOVA QSVC"
         else row["method"],
         "Balanced accuracy": row["metrics"]["balanced_accuracy"],
         "Sensitivity": row["metrics"]["sensitivity"], "Specificity": row["metrics"]["specificity"],
         "Qubits": row["qubits"], "Stability": row["selection"]["stability"],
         "Work proxy": row["selection"]["work"], "Outer kernel (s)": row["kernel_seconds"],
         "Selected features": ", ".join(input_label(name) for name in row["features"])}
        for fold in study["folds"] for row in fold["results"]
    ])
    score_columns = ["Balanced accuracy", "Sensitivity", "Specificity"]
    summary = rows.groupby("Method", sort=False)[score_columns].mean().mul(100).add_suffix(" (%)")
    st.dataframe(summary.round(2), width="stretch")
    with st.expander("Per-fold scores, selected features, and search time"):
        details = rows.copy()
        details[score_columns] = details[score_columns].mul(100).round(2)
        st.dataframe(details.rename(columns={name: f"{name} (%)" for name in score_columns}),
                     hide_index=True, width="stretch")
        st.dataframe(pd.DataFrame([
            {"Outer fold": fold["fold"],
             "Original search (s)": fold["original_search"]["search_seconds"],
             "Repeated search including ANOVA candidates (s)": fold["repeated_search"]["search_seconds"]}
            for fold in study["folds"]
        ]).round(2), hide_index=True, width="stretch")
        st.caption("Work is a proxy for all inner splits of the selected candidate. Times describe local statevector simulation.")


def research(report, repeated):
    st.title("Research Insights")
    st.write("How much classification performance can a small clinical feature budget retain, and how does the fidelity kernel compare with an RBF kernel on identical examples?")
    repeated_cv_study(repeated)
    st.subheader("Original benchmark setup")
    st.write("The original benchmark used a stratified 75/25 split. The later follow-up used five outer folds. Cross-validation on training records selects inputs and tunes balanced accuracy. The matched experiment shares rows, inputs and angle preprocessing across both kernels.")
    st.write("The symptom scenario uses demographic and symptom fields. The clinical scenario adds laboratory tests and vital signs. AMH and ultrasound measurements appear in the separate diagnostic-assisted scenario because they can overlap with diagnostic criteria.")
    st.subheader("Quantum configuration")
    st.write("A one-repetition, linearly entangled ZZ circuit maps each reduced feature vector to a state. Squared overlaps between exact statevectors form the QSVC kernel.")
    if report:
        quantum = [
            {"Scenario": SCENARIOS[r["scenario"]], **r["quantum"]}
            for r in report["results"] if r["quantum"]
        ]
        if quantum:
            st.dataframe(quantum, hide_index=True)
        for item in report["failures"]:
            st.warning(f"{item['scenario']}: {item['error']}")
        comparison(report, matched_only=True)
    exploratory_study(report)
    qamo_study(report)
    st.subheader("Limitations and future work")
    st.write("The cohort is retrospective. External validation, prospective outcomes, model calibration, and hardware-noise experiments are future work. Exact statevector timings describe this simulator and machine.")


st.sidebar.title("Qureva AI")
st.sidebar.caption("PMOS research · CSE Mini-Project")
page = st.sidebar.radio("Navigation", PAGES, label_visibility="collapsed",
                        format_func=lambda name: "PMOS Prediction" if name == "PCOS Prediction" else name)
try:
    report = read_saved_report(RUN)
    if not {"data", "results", "failures"} <= report.keys():
        raise ValueError("This directory does not contain the original benchmark report.")
except (OSError, ValueError) as exc:
    report = None
    if not isinstance(exc, FileNotFoundError):
        st.error(f"Could not read the experiment report. {exc}")
if page in {"Overview", "Research Insights"}:
    repeated = repeated_report(report)
    if page == "Overview":
        overview(report, repeated)
    else:
        research(report, repeated)
elif report:
    if page == "Model Comparison":
        st.title(page)
        comparison(report)
    else:
        {"Dataset Explorer": explore, "PCOS Prediction": prediction, "Explainable AI": explain}[page](report)
else:
    st.title("PMOS Prediction" if page == "PCOS Prediction" else page)
if not report:
    st.info("Restore the original report.json and model files in runs/pcos, or set PCOS_RUN_DIR to your saved run. Train only if you need to recreate missing artifacts. See the README.")
