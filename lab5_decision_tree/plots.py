import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def main():
    plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    summary = json.loads((RESULTS / "results.json").read_text())
    curves = pd.read_csv(RESULTS / "curves.csv")
    metrics = summary["metrics"]["test"]
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.6))
    axes[0].plot(curves["fpr"], curves["tpr"], color="black", marker="o", markersize=3)
    axes[0].plot([0, 1], [0, 1], "--", color="0.5", linewidth=1)
    axes[0].set(xlabel="FPR", ylabel="TPR (Recall)",
                title=f"ROC: AUC = {metrics['auc_roc']:.4f}")
    axes[1].plot(curves["recall"], curves["precision"], color="black", marker="o", markersize=3)
    baseline = summary["class_counts_by_split"]["test"]["p"] / summary["n_test"]
    axes[1].axhline(baseline, linestyle="--", color="0.5", linewidth=1,
                    label=f"Доля класса p: {baseline:.4f}")
    axes[1].set(xlabel="Recall", ylabel="Precision",
                title=f"PR: AUC = {metrics['auc_pr']:.4f}")
    axes[1].legend(loc="lower left", fontsize=8)
    working_threshold = summary["threshold"]
    working_point = curves.loc[curves["threshold"] >= working_threshold].iloc[-1]
    label_positions = {
        "fpr": {3: (6, -14), 4: (-6, 6), 6: (-4, 10)},
        "recall": {3: (-5, -13), 4: (0, 12), 5: (-9, -15),
                   6: (0, 21), 7: (-15, -18), 8: (-3, -14)},
    }
    for ax, (x_column, y_column) in zip(axes, [("fpr", "tpr"), ("recall", "precision")]):
        ax.set_xlim(-0.02, 1.02)
        ax.set_ylim(-0.02, 1.12)
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1])
        ax.grid(alpha=0.2)
        for i, row in curves.iterrows():
            x, y = row[x_column], row[y_column]
            value = row["threshold"]
            label = "∞" if value == float("inf") else f"{value:.4f}".rstrip("0").rstrip(".").replace(".", ",")
            dx = 5 if x < 0.8 else -5
            dy = 6 if i % 2 == 0 or y < 0.1 else -13
            if len(curves) == 10:
                dx, dy = label_positions[x_column].get(i, (dx, dy))
            if i == working_point.name:
                ax.plot(x, y, marker="D", markersize=6, markerfacecolor="white",
                        markeredgecolor="black", zorder=4)
            ax.annotate(label, (x, y), xytext=(dx, dy), textcoords="offset points",
                        ha="left" if dx > 0 else "right" if dx < 0 else "center", fontsize=9,
                        arrowprops=dict(arrowstyle="-", color="0.45", lw=0.6, shrinkB=4),
                        bbox=dict(facecolor="white", edgecolor="none", pad=0.4))
    fig.tight_layout()
    fig.savefig(RESULTS / "plot1_roc_pr.png", dpi=230)
    plt.close(fig)

    tree = json.loads((RESULTS / "tree.json").read_text())
    children = list(tree["children"].items())
    fig, ax = plt.subplots(figsize=(9.4, 2.2))
    ax.set_xlim(-0.5, len(children) - 0.5)
    ax.set_ylim(0, 1)
    ax.axis("off")
    center = (len(children) - 1) / 2
    ax.text(center, 0.88, "Цвет ножки выше кольца\nstalk_color_above_ring",
            ha="center", va="center", fontsize=10,
            bbox=dict(boxstyle="square,pad=0.35", fc="white", ec="black", lw=0.7))
    for i, (value, child) in enumerate(children):
        ax.plot([center, i], [0.70, 0.38], color="0.4", lw=0.7)
        ax.text(i, 0.22, f"{value}\nn={child['n_samples']}\nP(p)={child['proba']:.2f}",
                ha="center", va="center", fontsize=8,
                bbox=dict(boxstyle="square,pad=0.3", fc="0.95", ec="black", lw=0.6))
    fig.tight_layout(pad=0.5)
    fig.savefig(RESULTS / "plot2_tree_root.png", dpi=230)
    plt.close(fig)
    print("Графики ЛР5 сохранены в", RESULTS)


if __name__ == "__main__":
    main()
