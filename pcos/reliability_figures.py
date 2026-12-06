"""Generate aggregate figures from the saved reliability evaluation."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import ConfusionMatrixDisplay
import numpy as np


def save_figures(report, directory):
    models = report["summary"]["models"]
    chosen = ["Full logistic", "Full random forest", "Matched RBF SVM", "Matched QSVC",
              "Classical average", "Hybrid average"]
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    for name in chosen:
        points = [row["mean"] for row in models[name]["curve"]]
        ax.plot([point["coverage"] for point in points], [point["risk"] for point in points],
                marker="o", label=name)
    ax.set(xlabel="Observed outer-fold coverage", ylabel="Mean retained classification error",
           title="Risk–coverage at training-selected margins")
    ax.legend(ncols=2)
    fig.savefig(directory / "risk-coverage.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5), layout="constrained")
    for name in chosen:
        traces = [fold["models"][name]["sensitivity_specificity"] for fold in report["folds"]]
        sensitivity, specificity = [
            np.mean([[point[key] for point in row] for row in traces], axis=0)
            for key in ("sensitivity", "specificity")
        ]
        ax.plot(specificity, sensitivity, label=name)
    ax.set(xlabel="Mean specificity", ylabel="Mean sensitivity",
           title="Exploratory threshold sweep · symptom-only classification")
    ax.legend(fontsize=8)
    fig.savefig(directory / "threshold-tradeoff.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(10, 6), layout="constrained")
    for ax, name in zip(axes.flat, chosen):
        ConfusionMatrixDisplay(np.array(models[name]["curve"][2]["confusion_matrix"]),
                               display_labels=["Negative", "Positive"]).plot(ax=ax, colorbar=False)
        ax.set_title(name, fontsize=10)
    fig.suptitle("Retained cases · target 80% coverage")
    fig.savefig(directory / "retained-confusion.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 6), layout="constrained")
    ax.plot([0, 1], [0, 1], color="gray", linestyle="--", label="Ideal agreement")
    for name, key in (("Full logistic", "native_bins"), ("Full logistic", "calibrated_bins"),
                      ("Matched RBF SVM", "calibrated_bins"), ("Matched QSVC", "calibrated_bins"),
                      ("Hybrid average", "calibrated_bins")):
        bins = zip(*(fold["models"][name][key] for fold in report["folds"]))
        points = []
        for group in bins:
            count = sum(b["count"] for b in group)
            if count:
                points.append((sum(b["probability_sum"] for b in group) / count,
                               sum(b["positive_count"] for b in group) / count))
        if points:
            ax.plot(*zip(*points), marker="o", label=f"{name} · {'native' if key == 'native_bins' else 'calibrated inputs'}")
    ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="Mean model probability",
           ylabel="Observed positive fraction", title="Pooled outer-fold reliability · five fixed bins")
    ax.legend(fontsize=8)
    fig.savefig(directory / "calibration.png", dpi=150)
    plt.close(fig)
