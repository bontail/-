from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
SEED = 42
COLUMNS = [
    "class", "cap_shape", "cap_surface", "cap_color", "bruises", "odor",
    "gill_attachment", "gill_spacing", "gill_size", "gill_color",
    "stalk_shape", "stalk_root", "stalk_surface_above_ring",
    "stalk_surface_below_ring", "stalk_color_above_ring",
    "stalk_color_below_ring", "veil_type", "veil_color", "ring_number",
    "ring_type", "spore_print_color", "population", "habitat",
]


class Node:
    def __init__(self, proba: float, n_samples: int) -> None:
        self.proba: float = float(proba)
        self.n_samples: int = n_samples
        self.feature: str | None = None
        self.children: dict[str, Node] = {}

    @property
    def is_leaf(self) -> bool:
        return self.feature is None


def entropy(y: np.ndarray) -> float:
    if len(y) == 0:
        return 0.0
    p = float(y.mean())
    if p == 0 or p == 1:
        return 0.0
    return float(-p * np.log2(p) - (1 - p) * np.log2(1 - p))


def information_gain(column: pd.Series, y: np.ndarray) -> float:
    remaining_entropy = 0.0
    for value in column.unique():
        mask = (column == value).to_numpy()
        group = y[mask]
        weight = len(group) / len(y)
        remaining_entropy += weight * entropy(group)
    return entropy(y) - remaining_entropy


def build_tree(
    X: pd.DataFrame, y: np.ndarray, features: list[str], min_samples: int = 5,
) -> Node:
    proba = float(y.mean()) if len(y) else 0.0
    node = Node(proba, len(y))
    if len(y) < min_samples or proba in (0, 1) or not features:
        return node

    best_feature: str | None = None
    best_gain = sys.float_info.epsilon
    for feature in features:
        gain = information_gain(X[feature], y)
        if gain > best_gain:
            best_feature = feature
            best_gain = gain

    if best_feature is None:
        return node

    node.feature = best_feature
    remaining = features.copy()
    remaining.remove(best_feature)
    for value in X[best_feature].unique():
        mask = (X[best_feature] == value).to_numpy()
        child = build_tree(X.loc[mask], y[mask], remaining, min_samples)
        node.children[str(value)] = child
    return node


def predict_proba(node: Node, row: pd.Series) -> float:
    while node.feature is not None:
        value = str(row[node.feature])
        if value not in node.children:
            break
        node = node.children[value]
    return node.proba


def calculate_metrics(
    actual: np.ndarray, predicted: np.ndarray,
) -> dict[str, int | float]:
    tp = fp = fn = tn = 0
    for truth, guess in zip(actual, predicted):
        if truth == 1 and guess == 1:
            tp += 1
        elif truth == 0 and guess == 1:
            fp += 1
        elif truth == 1 and guess == 0:
            fn += 1
        else:
            tn += 1

    accuracy = (tp + tn) / len(actual)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "accuracy": accuracy, "precision": precision, "recall": recall, "f1": f1,
    }


def threshold_curves(actual: np.ndarray, scores: np.ndarray) -> pd.DataFrame:
    positives = int(actual.sum())
    negatives = len(actual) - positives
    if positives == 0 or negatives == 0:
        raise ValueError("Для ROC нужны оба класса")

    rows = [{
        "threshold": float("inf"), "fpr": 0.0, "tpr": 0.0,
        "recall": 0.0, "precision": 1.0,
    }]
    thresholds = sorted(set(scores), reverse=True)
    for threshold in thresholds:
        predicted = (scores >= threshold).astype(int)
        metrics = calculate_metrics(actual, predicted)
        rows.append({
            "threshold": threshold,
            "fpr": metrics["fp"] / negatives,
            "tpr": metrics["recall"],
            "recall": metrics["recall"],
            "precision": metrics["precision"],
        })
    return pd.DataFrame(rows)


def trapezoid_area(x: list[float] | pd.Series, y: list[float] | pd.Series) -> float:
    area = 0.0
    for i in range(1, len(x)):
        width = x[i] - x[i - 1]
        average_height = (y[i] + y[i - 1]) / 2
        area += width * average_height
    return float(area)


def serialize_tree(node: Node) -> dict[str, Any]:
    children: dict[str, dict[str, Any]] = {}
    for value, child in node.children.items():
        children[value] = serialize_tree(child)
    return {
        "feature": node.feature,
        "proba": node.proba,
        "n_samples": node.n_samples,
        "children": children,
    }


def tree_summary(node: Node) -> dict[str, int]:
    nodes = 1
    leaves = 1 if node.is_leaf else 0
    depth = 0
    for child in node.children.values():
        summary = tree_summary(child)
        nodes += summary["nodes"]
        leaves += summary["leaves"]
        depth = max(depth, summary["depth"] + 1)
    return {"nodes": nodes, "leaves": leaves, "depth": depth}


def tree_text(node: Node, indent: str = "", branch: str = "корень") -> str:
    label = "лист" if node.is_leaf else node.feature
    lines = [f"{indent}{branch}: {label}; n={node.n_samples}; P(p)={node.proba:.4f}"]
    for value, child in node.children.items():
        lines.append(tree_text(child, indent + "  ", value))
    return "\n".join(lines)


def prepare_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    data = pd.read_csv(HERE / "mushrooms.data", header=None, names=COLUMNS)
    if data.shape[1] != len(COLUMNS) or not data["class"].isin(["e", "p"]).all():
        raise ValueError("Некорректная структура Mushrooms")

    rng = np.random.default_rng(SEED)
    feature_count = int(np.sqrt(len(COLUMNS) - 1)) + 1
    features = rng.choice(COLUMNS[1:], size=feature_count, replace=False).tolist()
    indices = rng.permutation(len(data))
    n_test = int(0.25 * len(data))
    test = data.iloc[indices[:n_test]]
    train = data.iloc[indices[n_test:]]
    return data, train, test, features


def evaluate_tree(
    tree: Node, part: pd.DataFrame,
) -> tuple[dict[str, int | float], pd.DataFrame]:
    actual = (part["class"] == "p").to_numpy(dtype=int)
    probabilities: list[float] = []
    for _, row in part.iterrows():
        probabilities.append(predict_proba(tree, row))
    scores = np.array(probabilities)
    predicted = (scores >= 0.5).astype(int)
    metrics = calculate_metrics(actual, predicted)
    predictions = pd.DataFrame({
        "row_index": part.index, "actual": actual,
        "score": scores, "predicted": predicted,
    })
    return metrics, predictions


def save_results(
    data: pd.DataFrame,
    train: pd.DataFrame,
    test: pd.DataFrame,
    features: list[str],
    tree: Node,
    evaluations: dict[str, dict[str, int | float]],
    predictions: list[pd.DataFrame],
    curves: pd.DataFrame,
) -> None:
    pd.concat(predictions, ignore_index=True).to_csv(
        RESULTS / "predictions.csv", index=False,
    )
    pd.DataFrame(evaluations).T.to_csv(RESULTS / "metrics.csv", index_label="split")
    curves.to_csv(RESULTS / "curves.csv", index=False)

    metrics = evaluations["test"]
    confusion = pd.DataFrame(
        [[metrics["tn"], metrics["fp"]], [metrics["fn"], metrics["tp"]]],
        index=["actual_0", "actual_1"], columns=["predicted_0", "predicted_1"],
    )
    confusion.to_csv(RESULTS / "confusion_matrix.csv")
    data.describe(include="all").T.to_csv(RESULTS / "statistics.csv")

    counts = []
    for feature in features:
        for value, count in data[feature].value_counts().items():
            counts.append({"feature": feature, "value": value, "count": int(count)})
    pd.DataFrame(counts).to_csv(RESULTS / "category_counts.csv", index=False)

    y_train = (train["class"] == "p").to_numpy(dtype=int)
    gains: dict[str, float] = {}
    for feature in features:
        gains[feature] = float(information_gain(train[feature], y_train))
    pd.DataFrame(list(gains.items()), columns=["feature", "gain"]).to_csv(
        RESULTS / "root_information_gain.csv", index=False,
    )

    class_counts: dict[str, int] = {}
    for value, count in data["class"].value_counts().items():
        class_counts[value] = int(count)
    split_counts: dict[str, dict[str, int]] = {}
    for name, part in (("train", train), ("test", test)):
        split_counts[name] = {}
        for value, count in part["class"].value_counts().items():
            split_counts[name][value] = int(count)

    summary = {
        "seed": SEED, "shape": list(data.shape), "selected_features": features,
        "n_train": len(train), "n_test": len(test), "class_counts": class_counts,
        "missing_stalk_root": int((data["stalk_root"] == "?").sum()),
        "threshold": 0.5, "min_samples": 5,
        "root_feature": tree.feature, "root_gains": gains,
        "tree_summary": tree_summary(tree), "metrics": evaluations,
        "class_counts_by_split": split_counts,
    }
    (RESULTS / "tree.json").write_text(
        json.dumps(serialize_tree(tree), indent=2), encoding="utf-8",
    )
    (RESULTS / "tree.txt").write_text(tree_text(tree) + "\n", encoding="utf-8")
    (RESULTS / "results.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    data, train, test, features = prepare_data()
    y_train = (train["class"] == "p").to_numpy(dtype=int)
    tree = build_tree(train[features], y_train, features)

    evaluations: dict[str, dict[str, int | float]] = {}
    predictions: list[pd.DataFrame] = []
    for name, part in (("train", train), ("test", test)):
        metrics, table = evaluate_tree(tree, part)
        evaluations[name] = metrics
        table.insert(1, "split", name)
        predictions.append(table)

    test_predictions = predictions[1]
    curves = threshold_curves(
        test_predictions["actual"].to_numpy(), test_predictions["score"].to_numpy(),
    )
    evaluations["test"]["auc_roc"] = trapezoid_area(curves["fpr"], curves["tpr"])
    evaluations["test"]["auc_pr"] = trapezoid_area(curves["recall"], curves["precision"])
    save_results(data, train, test, features, tree, evaluations, predictions, curves)

    print("Признаки:", ", ".join(features))
    print(f"Train: {len(train)}; test: {len(test)}; корень: {tree.feature}")
    print(pd.DataFrame(evaluations).T.to_string(float_format=lambda x: f"{x:.4f}"))
    print("Дерево:", tree_summary(tree))
    print("Результаты сохранены в", RESULTS)


if __name__ == "__main__":
    main()
