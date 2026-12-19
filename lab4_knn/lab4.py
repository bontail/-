import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
RESULTS = HERE / "results"
SEED = 42
LABELS = [1, 2, 3]
KS = [3, 5, 7, 10, 15]
COLUMNS = [
    "class", "alcohol", "malic_acid", "ash", "alcalinity_of_ash", "magnesium",
    "total_phenols", "flavanoids", "nonflavanoid_phenols", "proanthocyanins",
    "color_intensity", "hue", "od280_od315", "proline"
]
FEATURES = COLUMNS[1:]


def read_data() -> pd.DataFrame:
    """Читает Wine, выводит статистику и сохраняет её в CSV."""
    df = pd.read_csv(HERE / "wine.data", header=None, names=COLUMNS)
    print("Размер датасета:", df.shape)
    print("Пропуски:", int(df.isna().sum().sum()))
    stats = df.describe()
    print("\nСтатистика:\n", stats.T.to_string())
    stats.T.to_csv(RESULTS / "statistics.csv")
    return df


def split_data(
    df: pd.DataFrame,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Перемешивает строки и возвращает train (80%) и test (20%)."""
    idx = rng.permutation(len(df))
    n_test = int(0.2 * len(df))
    test = df.iloc[idx[:n_test]].copy()
    train = df.iloc[idx[n_test:]].copy()
    return train, test


def clean_data(
    train: pd.DataFrame,
    test: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Заполняет пропуски признаков медианами, рассчитанными по train."""
    medians = train[FEATURES].median()
    for part in (train, test):
        part[FEATURES] = part[FEATURES].fillna(medians)
    return train, test


def get_scaling(train: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Возвращает средние и стандартные отклонения признаков по train."""
    return train[FEATURES].mean(), train[FEATURES].std()


def get_models(rng: np.random.Generator) -> dict[str, list[str]]:
    """Возвращает случайный и фиксированный наборы из четырёх признаков."""
    random_features = rng.choice(FEATURES, size=4, replace=False).tolist()
    fixed_features = ["alcohol", "flavanoids", "color_intensity", "proline"]
    return {
        "Модель 1: случайные признаки": random_features,
        "Модель 2: фиксированные признаки": fixed_features,
    }


def prepare(
    part: pd.DataFrame,
    cols: list[str],
    mu: pd.Series,
    sigma: pd.Series,
) -> tuple[np.ndarray, np.ndarray]:
    """Стандартизует выбранные признаки и возвращает X и классы y.

    Средние mu и стандартные отклонения sigma передаются от train.
    """
    X = ((part[cols] - mu[cols]) / sigma[cols]).to_numpy()
    y = part["class"].to_numpy(dtype=int)
    return X, y


def distance(first: np.ndarray, second: np.ndarray) -> float:
    """Считает евклидово расстояние между двумя объектами."""
    total = 0.0
    for i in range(len(first)):
        total += (first[i] - second[i]) ** 2
    return float(np.sqrt(total))


def choose_class(neighbors: np.ndarray) -> int:
    """Выбирает класс по большинству голосов; при ничьей — меньшую метку."""
    votes = {}
    for value in neighbors:
        label = int(value)
        if label not in votes:
            votes[label] = 0
        votes[label] += 1
    best_label = min(votes)
    for label in sorted(votes):
        if votes[label] > votes[best_label]:
            best_label = label
    return best_label


def knn_predict(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_test: np.ndarray,
    k: int,
) -> np.ndarray:
    """Находит k ближайших объектов train и предсказывает классы X_test."""
    if k < 1 or k > len(X_train):
        raise ValueError("k должно быть от 1 до количества объектов train")
    predictions = np.zeros(len(X_test), dtype=int)
    for i in range(len(X_test)):
        distances = np.zeros(len(X_train))
        for j in range(len(X_train)):
            distances[j] = distance(X_test[i], X_train[j])
        nearest = np.argsort(distances, kind="stable")[:k]
        predictions[i] = choose_class(y_train[nearest])
    return predictions


def calculate_accuracy(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Возвращает долю объектов, для которых класс предсказан правильно."""
    correct = 0
    for i in range(len(actual)):
        if actual[i] == predicted[i]:
            correct += 1
    return correct / len(actual)


def confusion_matrix(
    actual: np.ndarray,
    predicted: np.ndarray,
    labels: list[int],
) -> np.ndarray:
    """Считает матрицу ошибок: строки — фактические классы, столбцы — прогнозы."""
    matrix = np.zeros((len(labels), len(labels)), dtype=int)
    for i in range(len(actual)):
        row = labels.index(int(actual[i]))
        column = labels.index(int(predicted[i]))
        matrix[row][column] += 1
    return matrix


def evaluate_model(
    name: str,
    cols: list[str],
    train: pd.DataFrame,
    test: pd.DataFrame,
    mu: pd.Series,
    sigma: pd.Series,
) -> dict:
    """Проверяет один набор признаков при всех значениях k."""
    X_train, y_train = prepare(train, cols, mu, sigma)
    X_test, y_test = prepare(test, cols, mu, sigma)
    runs = []
    print("\n" + name)
    print("Признаки:", cols)
    for k in KS:
        predicted = knn_predict(X_train, y_train, X_test, k)
        accuracy = calculate_accuracy(y_test, predicted)
        matrix = confusion_matrix(y_test, predicted, LABELS)
        runs.append({
            "k": k,
            "accuracy": accuracy,
            "cm": matrix.tolist(),
            "predictions": predicted.tolist(),
        })
        print(f"k = {k}, accuracy = {accuracy:.4f}")
        print(matrix)
    return {"name": name, "features": cols, "runs": runs}


def evaluate_models(
    models: dict[str, list[str]],
    train: pd.DataFrame,
    test: pd.DataFrame,
    mu: pd.Series,
    sigma: pd.Series,
) -> list[dict]:
    """Сравнивает два набора признаков на одной тестовой выборке."""
    results = []
    for name, cols in models.items():
        result = evaluate_model(name, cols, train, test, mu, sigma)
        results.append(result)
    return results


def save_results(
    models: list[dict],
    df: pd.DataFrame,
    train: pd.DataFrame,
    test: pd.DataFrame,
    mu: pd.Series,
    sigma: pd.Series,
) -> None:
    """Сохраняет метрики, прогнозы, матрицы ошибок и параметры подготовки."""
    metrics = []
    predictions = []
    for model in models:
        for run in model["runs"]:
            correct = 0
            for index, actual, predicted in zip(test.index, test["class"], run["predictions"]):
                if actual == predicted:
                    correct += 1
                predictions.append({
                    "model": model["name"], "k": run["k"], "row": int(index),
                    "actual": int(actual), "predicted": predicted,
                })
            metrics.append({
                "model": model["name"], "k": run["k"], "accuracy": run["accuracy"],
                "correct": correct, "test_count": len(test),
            })
    pd.DataFrame(metrics).to_csv(RESULTS / "model_results.csv", index=False)
    pd.DataFrame(predictions).to_csv(RESULTS / "predictions.csv", index=False)
    class_counts = {}
    for label in LABELS:
        class_counts[str(label)] = int((df["class"] == label).sum())
    experiment = {
        "seed": SEED,
        "train_count": len(train), "test_count": len(test),
        "train_indices": train.index.tolist(), "test_indices": test.index.tolist(),
        "test_labels": test["class"].to_numpy(dtype=int).tolist(),
        "means": mu.to_dict(), "stds": sigma.to_dict(),
        "medians": train[FEATURES].median().to_dict(),
        "labels": LABELS, "class_counts": class_counts, "models": models,
    }
    (RESULTS / "results.json").write_text(
        json.dumps(experiment, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\nРезультаты сохранены в папке results.")


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEED)
    df = read_data()
    train, test = split_data(df, rng)
    train, test = clean_data(train, test)
    mu, sigma = get_scaling(train)
    models = get_models(rng)
    results = evaluate_models(models, train, test, mu, sigma)
    save_results(results, df, train, test, mu, sigma)


if __name__ == "__main__":
    main()
