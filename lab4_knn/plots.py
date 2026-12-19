import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
RESULTS = HERE / "results"
plt.rcParams.update({"font.size": 11})

experiment = json.loads((RESULTS / "results.json").read_text())
columns = ["class"] + list(experiment["means"])
df = pd.read_csv(HERE / "wine.data", header=None, names=columns)
models = experiment["models"]
labels = experiment["labels"]
ks = [run["k"] for run in models[0]["runs"]]

fig, axes = plt.subplots(4, 4, figsize=(15, 11))
for ax, col in zip(axes.flat, columns):
    ax.hist(df[col], bins=25, color="#7f5ba8", edgecolor="white")
    ax.set_title(col, fontsize=10)
for ax in axes.flat[len(columns):]:
    ax.axis("off")
fig.suptitle("Распределения признаков Wine")
fig.tight_layout()
fig.savefig(RESULTS / "plot1_histograms.png", dpi=140)
plt.close(fig)

fig = plt.figure(figsize=(8, 7))
ax = fig.add_subplot(projection="3d")
colors = {1: "#c0504d", 2: "#4a7ebb", 3: "#6aa84f"}
for label in labels:
    part = df[df["class"] == label]
    ax.scatter(part["alcohol"], part["flavanoids"], part["color_intensity"],
               s=25, color=colors[label], label=f"Класс {label}")
ax.set_xlabel("alcohol")
ax.set_ylabel("flavanoids")
ax.set_zlabel("color_intensity")
ax.set_title("3D-визуализация признаков Wine")
ax.legend()
fig.tight_layout()
fig.savefig(RESULTS / "plot2_3d_features.png", dpi=140)
plt.close(fig)

fig, axes = plt.subplots(2, len(ks), figsize=(4 * len(ks), 8))
for row, model in enumerate(models):
    for column, run in enumerate(model["runs"]):
        ax = axes[row, column]
        matrix = np.array(run["cm"])
        ax.imshow(matrix, cmap="Blues", vmin=0, vmax=16)
        for i in range(len(labels)):
            for j in range(len(labels)):
                color = "white" if matrix[i][j] > 8 else "black"
                ax.text(j, i, matrix[i][j], ha="center", va="center", color=color, fontsize=14)
        ax.set_xticks(range(len(labels)), labels)
        ax.set_yticks(range(len(labels)), labels)
        ax.set_title(f"М{row + 1}, k = {run['k']}, accuracy = {run['accuracy']:.4f}")
        ax.set_xlabel("Предсказанный класс")
        if column == 0:
            ax.set_ylabel("Фактический класс")
fig.suptitle("Матрицы ошибок двух моделей при разных k")
fig.tight_layout()
fig.savefig(RESULTS / "plot3_confusion_matrices.png", dpi=140)
plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 4.5))
for model in models:
    accuracy = [run["accuracy"] for run in model["runs"]]
    ax.plot(ks, accuracy, marker="o", label=model["name"])
ax.set_xlabel("k")
ax.set_ylabel("Accuracy")
ax.set_xticks(ks)
ax.set_ylim(0.85, 1.02)
ax.set_title("Точность k-NN при разных k")
ax.legend()
ax.grid(alpha=0.25)
fig.tight_layout()
fig.savefig(RESULTS / "plot4_accuracy_vs_k.png", dpi=140)
plt.close(fig)

print("Сохранены четыре графика в results.")
