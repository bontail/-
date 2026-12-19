import json
from pathlib import Path
from typing import Literal, TypedDict

import numpy
import pandas
from numpy.typing import ArrayLike, NDArray

project_directory = Path(__file__).parent
results_directory = project_directory / "results"
random_seed: int = 42
test_set_fraction: float = 0.2
classification_threshold: float = 0.5
gradient_descent_learning_rates: list[float] = [0.001, 0.01, 0.1, 1]
gradient_descent_iteration_counts: list[int] = [100, 500, 2000]
newton_learning_rates: list[float] = [0.5, 1]
newton_iteration_counts: list[int] = [5, 10, 20]
model_selection_rule = "max test F1, then max test accuracy, then fewer iterations, then run_id"
feature_names: list[str] = ["Pclass", "Sex", "Age", "SibSp", "Parch", "Fare",
                           "HasCabin", "Embarked_C", "Embarked_Q"]
parameter_names = ["intercept"] + feature_names

FloatArray = NDArray[numpy.float64]
SurvivalLabels = NDArray[numpy.int64]
OptimizationMethod = Literal["gd", "newton"]
ExperimentSettings = tuple[OptimizationMethod, float, int]


class ClassificationMetrics(TypedDict):
    tp: int
    fp: int
    fn: int
    tn: int
    accuracy: float
    precision: float
    recall: float
    f1: float


class ExperimentResult(ClassificationMetrics):
    run_id: str
    method: OptimizationMethod
    lr: float
    iters: int
    train_loss: float
    test_loss: float


def run_experiments() -> None:
    passengers = pandas.read_csv(project_directory / "titanic.csv")
    training_data, test_data = split_training_and_test_data(passengers)
    training_features, training_labels, test_features, test_labels, preprocessing_parameters = (
        prepare_features_and_labels(training_data, test_data)
    )
    experiment_settings = build_experiment_settings()

    dataset_shape = passengers.shape
    training_passenger_count = len(training_data)
    test_passenger_count = len(test_data)
    experiment_count = len(experiment_settings)
    survival_counts = passengers["Survived"].value_counts().to_dict()
    training_survival_counts = training_data["Survived"].value_counts().to_dict()
    test_survival_counts = test_data["Survived"].value_counts().to_dict()
    survival_counts_by_split = {"train": training_survival_counts, "test": test_survival_counts}
    missing_value_counts = passengers.isna().sum()
    print("Обучение:", training_passenger_count, "Тест:", test_passenger_count,
          "Опытов:", experiment_count)

    experiment_results: list[ExperimentResult] = []
    loss_history_tables: list[pandas.DataFrame] = []
    weight_tables: list[pandas.DataFrame] = []
    prediction_tables: list[pandas.DataFrame] = []
    for optimization_method, learning_rate, iteration_count in experiment_settings:
        experiment_id = f"{optimization_method}_lr{learning_rate}_n{iteration_count}"
        model_weights, loss_history = train_logistic_regression(
            training_features, training_labels, optimization_method, learning_rate, iteration_count
        )
        survival_probabilities = predict_survival_probabilities(test_features, model_weights)
        predicted_survival = survival_probabilities >= classification_threshold

        experiment_result: ExperimentResult = {
            "run_id": experiment_id, "method": optimization_method,
            "lr": learning_rate, "iters": iteration_count,
            "train_loss": loss_history[-1],
            "test_loss": calculate_log_loss(test_labels, survival_probabilities),
            **calculate_classification_metrics(test_labels, predicted_survival)
        }
        experiment_results.append(experiment_result)
        loss_history_tables.append(pandas.DataFrame({
            "run_id": experiment_id, "iteration": range(iteration_count + 1), "loss": loss_history
        }))
        weight_tables.append(pandas.DataFrame({
            "run_id": experiment_id, "feature": parameter_names, "weight": model_weights
        }))
        prediction_tables.append(pandas.DataFrame({
            "run_id": experiment_id, "row_index": test_data.index, "PassengerId": test_data["PassengerId"],
            "actual": test_labels, "score": survival_probabilities,
            "predicted": predicted_survival.astype(int)
        }))

    results_table = pandas.DataFrame(experiment_results)
    print(results_table.round(4).to_string(index=False))
    ranked_results = results_table.sort_values(
        ["f1", "accuracy", "iters", "run_id"],
        ascending=[False, False, True, True]
    )
    best_experiment_index: int = ranked_results.index.to_list()[0]
    best_experiment = experiment_results[best_experiment_index]
    best_model_weights = weight_tables[best_experiment_index]["weight"].to_numpy(dtype=numpy.float64)
    best_test_probabilities = prediction_tables[best_experiment_index]["score"].to_numpy(dtype=numpy.float64)
    training_probabilities = predict_survival_probabilities(training_features, best_model_weights)
    training_predictions = training_probabilities >= classification_threshold
    best_model_training_metrics = calculate_classification_metrics(training_labels, training_predictions)
    print("Лучший вариант по F1:", best_experiment["run_id"])

    results_directory.mkdir(exist_ok=True)
    passengers.describe().T.to_csv(results_directory / "statistics.csv")
    missing_value_counts.to_csv(results_directory / "missing_values.csv", header=["count"])
    save_csv_table(results_table, "hyperparameter_results")
    save_csv_table(pandas.concat(loss_history_tables), "loss_history")
    save_csv_table(pandas.concat(weight_tables), "model_coefficients")
    save_csv_table(pandas.concat(prediction_tables), "predictions")
    save_csv_table(prediction_tables[best_experiment_index], "best_predictions")
    save_best_model_results(
        best_experiment, training_features, training_labels,
        best_model_weights, test_labels, best_test_probabilities
    )

    experiment_summary = {
        "seed": random_seed, "shape": dataset_shape,
        "features": feature_names, "threshold": classification_threshold,
        "n_train": training_passenger_count, "n_test": test_passenger_count,
        "n_experiments": experiment_count,
        "class_counts": survival_counts, "class_counts_by_split": survival_counts_by_split,
        "missing_values": missing_value_counts.to_dict(), "preprocessing": preprocessing_parameters,
        "best": best_experiment, "best_train_metrics": best_model_training_metrics,
        "selection_rule": model_selection_rule
    }
    with open(results_directory / "results.json", "w") as summary_file:
        json.dump(experiment_summary, summary_file, indent=2)


def split_training_and_test_data(passengers: pandas.DataFrame) -> tuple[pandas.DataFrame, pandas.DataFrame]:
    shuffled_indices = numpy.random.default_rng(random_seed).permutation(len(passengers))
    test_set_size = int(len(passengers) * test_set_fraction)
    training_data = passengers.iloc[shuffled_indices[test_set_size:]]
    test_data = passengers.iloc[shuffled_indices[:test_set_size]]
    return training_data, test_data


def prepare_features_and_labels(
    training_data: pandas.DataFrame, test_data: pandas.DataFrame
) -> tuple[FloatArray, SurvivalLabels, FloatArray, SurvivalLabels, dict[str, object]]:
    training_data = training_data.copy()
    test_data = test_data.copy()
    numeric_columns = ["Pclass", "Age", "SibSp", "Parch", "Fare"]
    column_medians = training_data.loc[:, numeric_columns].median()
    most_common_port = str(training_data["Embarked"].mode().iloc[0])
    for passenger_table in [training_data, test_data]:
        passenger_table[numeric_columns] = passenger_table[numeric_columns].fillna(column_medians)
        passenger_table["Embarked"] = passenger_table["Embarked"].fillna(most_common_port)
        passenger_table["Sex"] = passenger_table.loc[:, "Sex"].map({"male": 0, "female": 1})
        passenger_table["HasCabin"] = passenger_table["Cabin"].notna().astype(int)
        passenger_table["Embarked_C"] = (passenger_table["Embarked"] == "C").astype(int)
        passenger_table["Embarked_Q"] = (passenger_table["Embarked"] == "Q").astype(int)

    feature_means = training_data.loc[:, feature_names].mean()
    feature_standard_deviations = training_data.loc[:, feature_names].std().replace(0, 1)
    for passenger_table in [training_data, test_data]:
        passenger_table[feature_names] = (
            passenger_table[feature_names] - feature_means
        ) / feature_standard_deviations
        passenger_table["intercept"] = 1

    preprocessing_parameters: dict[str, object] = {
        "medians": column_medians.to_dict(), "embarked_mode": most_common_port, "features": feature_names,
        "mean": feature_means.to_dict(), "std": feature_standard_deviations.to_dict(),
        "ddof": 1, "embarked_baseline": "S"
    }
    training_features = training_data[parameter_names].to_numpy(dtype=numpy.float64)
    test_features = test_data[parameter_names].to_numpy(dtype=numpy.float64)
    training_labels = training_data["Survived"].to_numpy(dtype=numpy.int64)
    test_labels = test_data["Survived"].to_numpy(dtype=numpy.int64)
    return training_features, training_labels, test_features, test_labels, preprocessing_parameters


def apply_sigmoid(linear_scores: ArrayLike) -> FloatArray:
    with numpy.errstate(over="ignore"):
        score_array = numpy.asarray(linear_scores, dtype=numpy.float64)
        return numpy.asarray(1 / (1 + numpy.exp(-score_array)))


def predict_survival_probabilities(passenger_features: FloatArray, model_weights: FloatArray) -> FloatArray:
    linear_scores = numpy.zeros(len(passenger_features)) + model_weights[0]
    for feature_index in range(1, len(model_weights)):
        linear_scores += passenger_features[:, feature_index] * model_weights[feature_index]
    return apply_sigmoid(linear_scores)


def calculate_log_loss(actual_survival: SurvivalLabels, survival_probabilities: FloatArray) -> float:
    survival_probabilities = numpy.clip(survival_probabilities, 1e-12, 1 - 1e-12)
    survival_term = actual_survival * numpy.log(survival_probabilities)
    death_term = (1 - actual_survival) * numpy.log(1 - survival_probabilities)
    return float(-numpy.mean(survival_term + death_term))


def calculate_loss_gradient(passenger_features: FloatArray, prediction_errors: FloatArray) -> FloatArray:
    loss_gradient = numpy.zeros(passenger_features.shape[1])
    loss_gradient[0] = numpy.mean(prediction_errors)
    for feature_index in range(1, len(loss_gradient)):
        feature_values = passenger_features[:, feature_index]
        loss_gradient[feature_index] = numpy.mean(prediction_errors * feature_values)
    return loss_gradient


def calculate_newton_step(
    passenger_features: FloatArray, survival_probabilities: FloatArray, loss_gradient: FloatArray
) -> FloatArray:
    parameter_count = len(loss_gradient)
    hessian_matrix = numpy.zeros((parameter_count, parameter_count))
    sigmoid_derivatives = survival_probabilities * (1 - survival_probabilities)
    for row_index in range(parameter_count):
        for column_index in range(parameter_count):
            hessian_matrix[row_index, column_index] = numpy.mean(
                sigmoid_derivatives * passenger_features[:, row_index] * passenger_features[:, column_index]
            )
        hessian_matrix[row_index, row_index] += 1e-8
    return numpy.linalg.solve(hessian_matrix, loss_gradient)


def train_logistic_regression(
    training_features: FloatArray, training_labels: SurvivalLabels,
    optimization_method: OptimizationMethod, learning_rate: float, iteration_count: int
) -> tuple[FloatArray, list[float]]:
    model_weights = numpy.zeros(training_features.shape[1])
    survival_probabilities = predict_survival_probabilities(training_features, model_weights)
    loss_history = [calculate_log_loss(training_labels, survival_probabilities)]

    for _ in range(iteration_count):
        prediction_errors = survival_probabilities - training_labels
        loss_gradient = calculate_loss_gradient(training_features, prediction_errors)
        if optimization_method == "gd":
            update_direction = loss_gradient
        else:
            update_direction = calculate_newton_step(
                training_features, survival_probabilities, loss_gradient
            )

        for parameter_index in range(len(model_weights)):
            weight_change = learning_rate * update_direction[parameter_index]
            model_weights[parameter_index] = model_weights[parameter_index] - weight_change

        survival_probabilities = predict_survival_probabilities(training_features, model_weights)
        loss_history.append(calculate_log_loss(training_labels, survival_probabilities))
    return model_weights, loss_history


def calculate_classification_metrics(
    actual_survival: SurvivalLabels, predicted_survival: NDArray[numpy.bool_]
) -> ClassificationMetrics:
    true_positives = int(sum((actual_survival == 1) & (predicted_survival == 1)))
    true_negatives = int(sum((actual_survival == 0) & (predicted_survival == 0)))
    false_positives = int(sum((actual_survival == 0) & (predicted_survival == 1)))
    false_negatives = int(sum((actual_survival == 1) & (predicted_survival == 0)))
    accuracy = (true_positives + true_negatives) / len(actual_survival)
    predicted_survivor_count = true_positives + false_positives
    precision = true_positives / predicted_survivor_count if predicted_survivor_count else 0
    actual_survivor_count = true_positives + false_negatives
    recall = true_positives / actual_survivor_count if actual_survivor_count else 0
    f1_denominator = 2 * true_positives + false_positives + false_negatives
    f1_score = 2 * true_positives / f1_denominator if f1_denominator else 0
    return {
        "tp": true_positives, "fp": false_positives, "fn": false_negatives, "tn": true_negatives,
        "accuracy": accuracy, "precision": precision, "recall": recall, "f1": f1_score
    }


def build_experiment_settings() -> list[ExperimentSettings]:
    experiment_settings: list[ExperimentSettings] = []
    for learning_rate in gradient_descent_learning_rates:
        for iteration_count in gradient_descent_iteration_counts:
            experiment_settings.append(("gd", learning_rate, iteration_count))
    for learning_rate in newton_learning_rates:
        for iteration_count in newton_iteration_counts:
            experiment_settings.append(("newton", learning_rate, iteration_count))
    return experiment_settings


def save_csv_table(results_table: pandas.DataFrame, file_name: str) -> None:
    results_table.to_csv(results_directory / (file_name + ".csv"), index=False)


def save_best_model_results(
    best_experiment: ExperimentResult, training_features: FloatArray, training_labels: SurvivalLabels,
    best_model_weights: FloatArray, test_labels: SurvivalLabels, test_probabilities: FloatArray
) -> None:
    confusion_matrix = [
        [best_experiment["tn"], best_experiment["fp"]],
        [best_experiment["fn"], best_experiment["tp"]]
    ]
    confusion_matrix = pandas.DataFrame(
        confusion_matrix, index=pandas.Index(["actual_0", "actual_1"]),
        columns=pandas.Index(["predicted_0", "predicted_1"])
    )
    confusion_matrix.to_csv(results_directory / "best_confusion_matrix.csv")

    threshold_results = []
    for threshold_percent in range(5, 100, 5):
        tested_threshold = threshold_percent / 100
        predicted_survival = test_probabilities >= tested_threshold
        threshold_result = {
            "threshold": tested_threshold,
            **calculate_classification_metrics(test_labels, predicted_survival)
        }
        threshold_results.append(threshold_result)
    save_csv_table(pandas.DataFrame(threshold_results), "thresholds")

    if best_experiment["method"] == "gd":
        initial_gradient = calculate_loss_gradient(training_features, apply_sigmoid(0) - training_labels)
        first_step_table = pandas.DataFrame({
            "feature": parameter_names, "sum": initial_gradient * len(training_labels),
            "gradient": initial_gradient,
            "first_weight": -best_experiment["lr"] * initial_gradient, "final_weight": best_model_weights
        })
        print(first_step_table.round(6).to_string(index=False))
        save_csv_table(first_step_table, "first_step")


if __name__ == "__main__":
    run_experiments()
