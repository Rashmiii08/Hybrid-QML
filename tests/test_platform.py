import numpy as np
import pandas as pd
import pytest
from sklearn.model_selection import train_test_split

from pcos.data import CATEGORY_VALUES, TARGET, load_data
from pcos.models import pipeline
from pcos.predict import load_model, load_report, predict
from pcos.train import evaluate, metrics, run


@pytest.fixture
def dataset(tmp_path):
    rng = np.random.default_rng(42)
    y = np.tile([0, 1], 30)
    frame = pd.DataFrame({
        "Patient File No.": np.arange(1000, 1060),
        "Age (yrs)": rng.normal(28, 4, 60),
        "BMI": rng.normal(22 + 4 * y, 2, 60),
        "hair growth(Y/N)": np.where(rng.random(60) < .2, 1 - y, y),
        "Cycle(R/I)": 2 + 2 * rng.integers(0, 2, 60),
        "Follicle No. (L)": np.rint(rng.normal(7 + 6 * y, 2, 60)),
        TARGET: y,
    })
    frame.loc[0, "BMI"] = np.nan
    path = tmp_path / "fixture.csv"
    frame.to_csv(path, index=False)
    return path


def test_schema_and_labels(dataset):
    X, y, report = load_data(dataset)
    assert report["records"] == 60
    assert report["classes"] == {"0": 30, "1": 30}
    assert "Patient File No." not in X
    assert X["BMI"].isna().sum() == 1
    assert set(y) == {0, 1}
    raw = pd.read_csv(dataset)
    raw.loc[0, TARGET] = 2
    raw.to_csv(dataset, index=False)
    with pytest.raises(ValueError, match="Target"):
        load_data(dataset)


def test_workbook_sheet_detection(dataset, tmp_path):
    workbook = tmp_path / "fixture.xlsx"
    with pd.ExcelWriter(workbook) as writer:
        pd.DataFrame({"unrelated": [1]}).to_excel(writer, sheet_name="other", index=False)
        pd.read_csv(dataset).to_excel(writer, sheet_name="clinical", index=False)
    _, _, report = load_data(workbook)
    assert report["sheet"] == "clinical"
    assert report["sheets"] == ["other", "clinical"]


@pytest.mark.parametrize("name", ["Logistic Regression", "SVM", "Random Forest"])
def test_classical_pipeline(dataset, name):
    X, y, _ = load_data(dataset)
    train, test, y_train, y_test = train_test_split(X, y, stratify=y, random_state=42)
    assert set(train.index).isdisjoint(test.index)
    fitted = pipeline(name, 2, 42).fit(train, y_train)
    features = fitted["select"].selected_
    assert len(features) == 2
    assert len(fitted.predict(test[features])) == len(y_test)
    assert np.isfinite(fitted["prepare"].transform(X[features])).all()


def test_quantum_kernel():
    kernel = pipeline("QSVC", 2, 42)["model"].quantum_kernel
    gram = kernel.evaluate(np.array([[0.1, 0.2], [0.7, 1.2], [0.4, 2.2]]))
    np.testing.assert_allclose(gram, gram.T)
    np.testing.assert_allclose(gram.diagonal(), 1)
    assert 0 < gram[0, 1] < 1
    assert kernel.feature_map.num_qubits == 2


def test_qsvc_artifact_and_inference(dataset, tmp_path):
    X, y, _ = load_data(dataset)
    train, test, y_train, y_test = train_test_split(X, y, stratify=y, random_state=42)
    result = evaluate("QSVC", 2, "clinical", "matched", train, test, y_train, y_test, tmp_path)
    bundle = load_model(tmp_path, result["artifact"])
    inputs = test.iloc[0][bundle["features"]].to_dict()
    assert predict(bundle, inputs) == result["predictions"]["predicted"][0]
    with pytest.raises(ValueError, match="finite"):
        predict(bundle, {name: np.inf for name in inputs})
    with pytest.raises(FileNotFoundError):
        load_report(tmp_path)


def test_metrics():
    output = metrics([0, 0, 1, 1], [0, 1, 1, 1], [0, .7, .8, .9])
    assert output["confusion_matrix"] == [[1, 1], [0, 2]]
    assert output["sensitivity"] == 1
    assert output["specificity"] == .5


@pytest.fixture(scope="module")
def app_path():
    from pathlib import Path
    return Path(__file__).resolve().parents[1] / "app.py"


def test_end_to_end(dataset, tmp_path, monkeypatch, app_path):
    from streamlit.testing.v1 import AppTest

    output = tmp_path / "run"
    report = run(dataset, output, quantum_train=16, quantum_test=8, qubits=(2, 4))
    assert not report["failures"]
    assert load_report(output)["dataset_sha256"] == report["dataset_sha256"]
    pairs = {}
    for row in report["results"]:
        if row["cohort"] == "matched":
            pairs.setdefault((row["scenario"], row["budget"]), []).append(row)
    assert len(pairs) == 6
    assert all("Follicle No. (L)" not in r["features"]
               for r in report["results"] if r["scenario"] != "diagnostic_assisted")
    for first, second in pairs.values():
        assert first["features"] == second["features"]
        assert first["predictions"]["actual"] == second["predictions"]["actual"]
    monkeypatch.setenv("PCOS_RUN_DIR", str(output))
    app = AppTest.from_file(str(app_path)).run()
    for page in ("Dataset Explorer", "PCOS Prediction", "Model Comparison", "Explainable AI", "Research Insights"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception
    app.sidebar.radio[0].set_value("PCOS Prediction").run()
    app.button[0].click().run()
    assert app.error
    qsvc = next(row for row in report["results"] if row["model"] == "QSVC")
    app.selectbox[0].set_value(qsvc["artifact"]).run()
    assert {metric.label: metric.value for metric in app.metric} == {
        "Accuracy": f"{qsvc['metrics']['accuracy']:.1%}",
        "Sensitivity": f"{qsvc['metrics']['sensitivity']:.1%}",
        "Specificity": f"{qsvc['metrics']['specificity']:.1%}",
        "F1 score": f"{qsvc['metrics']['f1']:.3f}",
        "Training records": "16",
        "Test records": "8",
    }
    assert any(title.value == "Model Performance" for title in app.subheader)
    first_number = next(name for name in qsvc["features"] if name not in CATEGORY_VALUES)
    low, high = load_model(output, qsvc["artifact"])["observed_range"][first_number]
    app.number_input[0].set_value((low + high) / 2).run()
    app.button[0].click().run()
    assert not app.exception
    assert app.success
    app.sidebar.radio[0].set_value("Model Comparison").run()
    next(radio for radio in app.radio if radio.label == "Evaluation cohort").set_value("matched").run()
    assert not app.exception
    assert any(title.value == "Classical RBF SVM vs. Quantum QSVC" for title in app.subheader)
    assert set(app.dataframe[0].value["Train records"]) == {16}
    assert set(app.dataframe[0].value["Test records"]) == {8}
    assert set(app.dataframe[1].value["Model"]) == {"Matched RBF SVM", "QSVC"}


def test_app_missing_artifacts(monkeypatch, tmp_path, app_path):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("PCOS_RUN_DIR", str(tmp_path))
    app = AppTest.from_file(str(app_path)).run()
    assert not app.exception
    assert "Restore the original report.json and model files" in app.info[0].value
