"""Save visual summaries from the classical study's outer evaluations."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import ConfusionMatrixDisplay


def save_figures(report, directory):
    for scenario, detail in report["summary"].items():
        models = detail["models"]
        names = list(models)
        positions = np.arange(len(names))
        fig, ax = plt.subplots(figsize=(10, 5.6), layout="constrained")
        for field, label, color, offset in (
            ("accuracy", "Accuracy", "#244a70", -.17),
            ("balanced_accuracy", "Balanced accuracy", "#008a79", .17),
        ):
            ax.barh(positions + offset, [models[n]["mean"][field] for n in names],
                    height=.31, xerr=[models[n]["sd"][field] for n in names], capsize=2,
                    color=color, label=label)
        ax.set(yticks=positions, yticklabels=names, xlim=(0, 1.04),
               xlabel="Mean across outer folds (error bars: sample SD)",
               title=scenario.replace("_", " ").title())
        ax.invert_yaxis()
        fig.legend(loc="outside lower center", ncols=2)
        fig.savefig(directory / f"{scenario}-performance.png", dpi=150)
        plt.close(fig)

        fig, axes = plt.subplots(3, 3, figsize=(10, 9), layout="constrained")
        for ax, name in zip(axes.flat, names):
            ConfusionMatrixDisplay(np.array(models[name]["confusion_matrix"]),
                                   display_labels=["Negative", "Positive"]).plot(
                                       ax=ax, colorbar=False, cmap="Blues", values_format="d")
            ax.set_title(name, fontsize=10)
        fig.suptitle("Pooled outer-fold confusion matrices")
        fig.savefig(directory / f"{scenario}-confusion.png", dpi=150)
        plt.close(fig)

        importance = sorted(detail["permutation_importance"].items(), key=lambda item: item[1])[-12:]
        fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
        ax.barh([k for k, _ in importance], [v for _, v in importance], color="#008a79")
        ax.axvline(0, color="#25465a", linewidth=1)
        ax.set(xlabel="Mean change in balanced accuracy after shuffling",
               title="Outer-fold permutation importance · inner-selected family")
        fig.savefig(directory / f"{scenario}-importance.png", dpi=150)
        plt.close(fig)
