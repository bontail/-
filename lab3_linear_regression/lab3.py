import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
RESULTS = HERE / "results"
TARGET = "median_house_value"
BASELINE = "INLAND"
SEED = 42


def solve_system(matrix: np.ndarray, right: np.ndarray) -> list[float]:
    """Решает систему уравнений методом Гаусса.

    matrix содержит коэффициенты уравнений, right — их правые части.
    Возвращает список значений неизвестных.
    """
    size = len(right)
    equations = []
    for i in range(size):
        row = list(matrix[i])
        row.append(right[i])
        equations.append(row)

    for i in range(size):
        pivot = i
        for j in range(i + 1, size):
            if abs(equations[j][i]) > abs(equations[pivot][i]):
                pivot = j

        equations[i], equations[pivot] = equations[pivot], equations[i]

        for j in range(i + 1, size):
            factor = equations[j][i] / equations[i][i]
            for k in range(i, size + 1):
                equations[j][k] -= factor * equations[i][k]

    coefficients = [0.0] * size
    for i in range(size - 1, -1, -1):
        value = equations[i][size]
        for j in range(i + 1, size):
            value -= equations[i][j] * coefficients[j]
        coefficients[i] = float(value / equations[i][i])

    return coefficients


def find_coefficients(X: np.ndarray, y: np.ndarray) -> list[float]:
    """Находит коэффициенты МНК для признаков X и правильных ответов y.

    Составляет нормальные уравнения и передаёт их в solve_system.
    Первый коэффициент — свободный член, остальные — веса признаков.
    """
    size = X.shape[1]
    matrix = np.zeros((size, size))
    right = np.zeros(size)

    for i in range(size):
        for j in range(size):
            matrix[i][j] = np.sum(X[:, i] * X[:, j])
        right[i] = np.sum(X[:, i] * y)

    return solve_system(matrix, right)


def predict(X: np.ndarray, coefficients: list[float]) -> np.ndarray:
    """Вычисляет прогноз для каждой строки X по найденным коэффициентам.

    Складывает произведения элементов строки на соответствующие веса.
    Возвращает массив прогнозов.
    """
    predictions = np.zeros(len(X))
    for i in range(len(X)):
        for j in range(len(coefficients)):
            predictions[i] += X[i][j] * coefficients[j]
    return predictions


def calculate_r2(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Считает R² по фактическим значениям actual и прогнозам predicted.

    Сравнивает сумму квадратов ошибок модели с ошибкой прогноза среднего.
    Возвращает числовую оценку качества.
    """
    error = np.sum((actual - predicted) ** 2)
    total = np.sum((actual - np.mean(actual)) ** 2)
    return float(1 - error / total)


def prepare(
    part: pd.DataFrame,
    cols: list[str],
    mu: pd.Series,
    sigma: pd.Series,
) -> tuple[np.ndarray, np.ndarray]:
    """Подготавливает таблицу part с выбранными признаками cols.

    Использует переданные среднее mu и стандартное отклонение sigma от train.
    Добавляет столбец единиц и возвращает матрицу X и фактические цены y.
    """
    X = ((part[cols] - mu[cols]) / sigma[cols]).to_numpy()
    X = np.column_stack([np.ones(len(X)), X])
    return X, part[TARGET].to_numpy()


def read_data() -> pd.DataFrame:
    """Читает housing.csv, выводит статистику и сохраняет её в CSV."""
    df = pd.read_csv(HERE / "housing.csv")
    print("Размер датасета:", df.shape)
    stats = df.describe()
    print("\nСтатистика по датасету:")
    print(stats.T.to_string())
    stats.T.to_csv(RESULTS / "statistics.csv")
    print("\nПропуски до обработки:\n", df.isna().sum()[df.isna().sum() > 0])
    return df


def split_data(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Перемешивает строки и возвращает train (80%) и test (20%)."""
    rng = np.random.default_rng(SEED)
    idx = rng.permutation(len(df))
    n_test = int(0.2 * len(df))
    test = df.iloc[idx[:n_test]].copy()
    train = df.iloc[idx[n_test:]].copy()
    return train, test


def clean_data(
    train: pd.DataFrame,
    test: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str], float]:
    """Заполняет пропуски и заменяет категории океана индикаторами.

    Возвращает обработанные таблицы, названия индикаторов и медиану train.
    """
    bedrooms_median = float(train["total_bedrooms"].median())
    for part in (train, test):
        part["total_bedrooms"] = part["total_bedrooms"].fillna(bedrooms_median)

    ocean_cols = []
    for value in sorted(train["ocean_proximity"].unique()):
        if value == BASELINE:
            continue
        col = f"ocean_{value.replace(' ', '_').replace('<', 'lt')}"
        ocean_cols.append(col)
        for part in (train, test):
            part[col] = (part["ocean_proximity"] == value).astype(float)

    train = train.drop(columns=["ocean_proximity"])
    test = test.drop(columns=["ocean_proximity"])
    return train, test, ocean_cols, bedrooms_median


def get_scaling(train: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Возвращает средние и стандартные отклонения признаков по train."""
    feature_cols = train.drop(columns=[TARGET]).columns.tolist()
    mu = train[feature_cols].mean()
    sigma = train[feature_cols].std()
    return mu, sigma


def get_models(ocean_cols: list[str]) -> dict[str, list[str]]:
    """Возвращает три набора признаков для сравнения моделей."""
    return {
        "Модель 1: только median_income": ["median_income"],
        "Модель 2: доход + география + возраст": [
            "median_income", "latitude", "longitude", "housing_median_age"
        ],
        "Модель 3: все базовые признаки": [
            "median_income", "latitude", "longitude", "housing_median_age",
            "total_rooms", "total_bedrooms", "population", "households"
        ] + ocean_cols,
    }


def train_model(
    name: str,
    cols: list[str],
    train: pd.DataFrame,
    test: pd.DataFrame,
    mu: pd.Series,
    sigma: pd.Series,
) -> tuple[dict, pd.DataFrame]:
    """Обучает одну модель и возвращает её метрики, веса и прогнозы test."""
    X_train, y_train = prepare(train, cols, mu, sigma)
    X_test, y_test = prepare(test, cols, mu, sigma)
    w = find_coefficients(X_train, y_train)
    pred_train = predict(X_train, w)
    pred_test = predict(X_test, w)
    r2_train = calculate_r2(y_train, pred_train)
    r2_test = calculate_r2(y_test, pred_test)
    mae = float(np.mean(np.abs(y_test - pred_test)))
    rmse = float(np.sqrt(np.mean((y_test - pred_test) ** 2)))
    result = {
        "name": name,
        "features": cols,
        "train": r2_train,
        "test": r2_test,
        "mae": mae,
        "rmse": rmse,
        "weights": w,
        "pairs": np.column_stack([y_test, pred_test])[::12].round(2).tolist(),
    }
    predictions = pd.DataFrame({"actual": y_test, "predicted": pred_test})
    print(f"\n{name}\n  R² train = {r2_train:.4f} | R² test = {r2_test:.4f}")
    print(f"  MAE test = {mae:.2f} | RMSE test = {rmse:.2f}")
    return result, predictions


def train_models(
    models: dict[str, list[str]],
    train: pd.DataFrame,
    test: pd.DataFrame,
    mu: pd.Series,
    sigma: pd.Series,
) -> tuple[list[dict], pd.DataFrame]:
    """Обучает три модели и выбирает лучшую по R² на test."""
    results = []
    best = None
    for name, cols in models.items():
        result, predictions = train_model(name, cols, train, test, mu, sigma)
        results.append(result)
        if best is None or result["test"] > best["test"]:
            best = result
            best_predictions = predictions
    print("\nЛучшая модель:", best["name"])
    return results, best_predictions


def save_results(
    results: list[dict],
    best_predictions: pd.DataFrame,
    train: pd.DataFrame,
    test: pd.DataFrame,
    bedrooms_median: float,
    mu: pd.Series,
    sigma: pd.Series,
) -> None:
    """Сохраняет метрики, коэффициенты, прогнозы и параметры подготовки."""
    metrics = []
    weights = []
    for result in results:
        metrics.append({
            "model": result["name"],
            "features_count": len(result["features"]),
            "r2_train": result["train"],
            "r2_test": result["test"],
            "mae_test": result["mae"],
            "rmse_test": result["rmse"],
        })
        for col, value in zip(["intercept"] + result["features"], result["weights"]):
            weights.append({"model": result["name"], "feature": col, "coefficient": value})

    pd.DataFrame(metrics).to_csv(RESULTS / "model_results.csv", index=False)
    pd.DataFrame(weights).to_csv(RESULTS / "model_coefficients.csv", index=False)
    best_predictions.to_csv(RESULTS / "best_predictions.csv", index=False)
    experiment = {
        "train_count": len(train),
        "test_count": len(test),
        "seed": SEED,
        "bedrooms_median": bedrooms_median,
        "baseline_category": BASELINE,
        "means": mu.to_dict(),
        "stds": sigma.to_dict(),
        "models": results,
    }
    (RESULTS / "results.json").write_text(
        json.dumps(experiment, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Базовая категория:", BASELINE)
    print("Медиана total_bedrooms по train:", bedrooms_median)
    print("Сохранены статистика, результаты, коэффициенты и прогнозы лучшей модели.")


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    df = read_data()
    train, test = split_data(df)
    train, test, ocean_cols, bedrooms_median = clean_data(train, test)
    mu, sigma = get_scaling(train)
    models = get_models(ocean_cols)
    results, best_predictions = train_models(models, train, test, mu, sigma)
    save_results(results, best_predictions, train, test, bedrooms_median, mu, sigma)


if __name__ == "__main__":
    main()
