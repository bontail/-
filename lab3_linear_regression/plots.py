from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
RESULTS = HERE / "results"
plt.rcParams.update({"font.size": 11})

df = pd.read_csv(HERE / "housing.csv")
metrics = pd.read_csv(RESULTS / "model_results.csv")
predictions = pd.read_csv(RESULTS / "best_predictions.csv")
num_cols = df.select_dtypes(include=np.number).columns

fig, axes = plt.subplots(3, 3, figsize=(14, 10))
for ax, col in zip(axes.flat, num_cols):
    ax.hist(df[col].dropna(), bins=40, color="#4a7ebb", edgecolor="white")
    ax.set_title(col, fontsize=13)
fig.suptitle("Распределения числовых признаков (California Housing)")
fig.tight_layout()
fig.savefig(RESULTS / "plot1_histograms.png", dpi=150)
plt.close(fig)

norm = (df[num_cols] - df[num_cols].mean()) / df[num_cols].std()
fig, ax = plt.subplots(figsize=(12, 5))
norm.boxplot(ax=ax, rot=30)
ax.set_title("Боксплоты признаков (стандартизованные значения)")
fig.tight_layout()
fig.savefig(RESULTS / "plot2_boxplots.png", dpi=150)
plt.close(fig)

corr = df[num_cols].corr()["median_house_value"].drop("median_house_value")
fig, ax = plt.subplots(figsize=(8, 4))
corr.sort_values().plot.barh(ax=ax, color="#c0504d")
ax.set_title("Корреляция признаков с median_house_value")
fig.tight_layout()
fig.savefig(RESULTS / "plot3_correlations.png", dpi=150)
plt.close(fig)

best = metrics.iloc[metrics["r2_test"].idxmax()]
fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(predictions["actual"], predictions["predicted"], s=5, alpha=0.3)
low = min(predictions["actual"].min(), predictions["predicted"].min())
high = max(predictions["actual"].max(), predictions["predicted"].max())
low = np.floor(low / 100000) * 100000
high = np.ceil(high / 100000) * 100000
ax.plot([low, high], [low, high], "k--", linewidth=1.8, label="Идеальный прогноз")
ax.set_xlim(low, high)
ax.set_ylim(low, high)
ax.set_aspect("equal", adjustable="box")
ax.legend(loc="upper left")
ax.set_xlabel("Фактическая стоимость, $")
ax.set_ylabel("Предсказанная стоимость, $")
ax.set_title(f"{best['model']}\nR² test = {best['r2_test']:.4f}")
fig.tight_layout()
fig.savefig(RESULTS / "plot4_pred_vs_actual.png", dpi=160)
plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 4))
positions = np.arange(len(metrics))
ax.bar(positions - 0.18, metrics["r2_train"], width=0.36, label="Train")
ax.bar(positions + 0.18, metrics["r2_test"], width=0.36, label="Test")
ax.set_xticks(positions, ["Модель 1", "Модель 2", "Модель 3"])
ax.set_ylim(0, 0.75)
ax.set_ylabel("R²")
ax.set_title("Сравнение трёх наборов признаков")
ax.legend()
fig.tight_layout()
fig.savefig(RESULTS / "plot5_model_comparison.png", dpi=160)
plt.close(fig)

print("Сохранены пять графиков.")
