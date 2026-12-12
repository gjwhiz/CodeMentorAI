
import pandas as pd
import numpy as np

from pathlib import Path

from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import VarianceThreshold
from sklearn.model_selection import (
    StratifiedGroupKFold,
    cross_validate
)

from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report
)

from baseline import predict_rule

ROOT = Path(__file__).resolve().parent.parent

df = pd.read_csv(
    ROOT / "data/processed/reference_features.csv"
)

original_df = pd.read_csv(
    ROOT / "data/processed/expanded_features.csv"
)

metadata = [
    "sample_id",
    "problem_id",
    "problem_family",
    "description",
    "source_code",
    "reference_code",
    "error_type"
]

original_columns = [
    column
    for column in original_df.columns
    if column not in metadata
]

numeric_columns = [
    column
    for column in df.columns
    if column not in metadata
]

difference_columns = [
    column
    for column in numeric_columns
    if column.startswith("diff_")
    or column.startswith("absdiff_")
]

structural_columns = [
    column
    for column in numeric_columns
    if column not in original_columns
    and column not in difference_columns
]

reference_columns = (
    difference_columns + structural_columns
)

y = df["error_type"]

labels = sorted(y.unique())

family_map = {
    "square": "powers",
    "cube_function": "powers",
    "summation": "numeric_accumulation",
    "sum_of_squares": "numeric_accumulation",
    "factorial": "numeric_accumulation",
    "counting": "conditional_counting",
    "positive_count": "conditional_counting",
    "vowel_count": "conditional_counting",
    "divisor_count": "conditional_counting",
    "digit_sum": "digit_processing",
    "digit_count": "digit_processing",
    "reverse_number": "digit_processing",
    "maximum_number": "maximum",
    "list_maximum": "maximum"
}

groups = df["problem_family"].map(
    lambda name: family_map.get(name, name)
)

cv = StratifiedGroupKFold(
    n_splits=3,
    shuffle=True,
    random_state=42
)

splits = list(
    cv.split(df, y, groups)
)

print("=" * 60)
print("REFERENCE-AWARE MODEL EXPERIMENT")

print("Samples:", len(df))
print("Classes:", y.nunique())
print("Problem groups:", groups.nunique())

print("\nFEATURE SETS")
print("Original:", len(original_columns))
print("Difference:", len(difference_columns))
print("Structural:", len(structural_columns))
print("Reference only:", len(reference_columns))
print("All features:", len(numeric_columns))

summary = []

print("\n" + "=" * 60)
print("RULE-BASED CLASSIFIER")

rule_predictions = df.apply(
    predict_rule,
    axis=1
)

rule_accuracy = []
rule_f1 = []

for i, (_, test) in enumerate(splits, 1):

    actual = y.iloc[test]
    predicted = rule_predictions.iloc[test]

    accuracy = accuracy_score(
        actual, predicted
    )

    f1 = f1_score(
        actual,
        predicted,
        labels=labels,
        average="macro",
        zero_division=0
    )

    rule_accuracy.append(accuracy)
    rule_f1.append(f1)

    print(
        f"Fold {i}: "
        f"Accuracy={accuracy:.4f}, "
        f"F1={f1:.4f}"
    )

print(
    "Mean accuracy:",
    round(np.mean(rule_accuracy), 4)
)

print(
    "Mean macro F1:",
    round(np.mean(rule_f1), 4)
)

print(
    "Unknown predictions:",
    sum(rule_predictions == "unknown")
)

print("\nRule-based classification report:")

print(classification_report(
    y,
    rule_predictions,
    labels=labels,
    zero_division=0
))

summary.append({
    "model": "Rule Based",
    "features": "Structural Rules",
    "accuracy": np.mean(rule_accuracy),
    "macro_f1": np.mean(rule_f1),
    "training_accuracy": np.nan
})


experiments = [
    ("Dummy", "Original", original_columns),
    ("SVM", "Original", original_columns),
    ("SVM", "Difference", difference_columns),
    ("SVM", "Structural", structural_columns),
    ("SVM", "Reference Only", reference_columns),
    ("SVM", "All Features", numeric_columns),
    ("Random Forest", "Reference Only", reference_columns),
    ("Random Forest", "All Features", numeric_columns)
]


for model_name, feature_name, columns in experiments:

    X = df[columns]

    if model_name == "Dummy":

        model = DummyClassifier(
            strategy="most_frequent"
        )

    elif model_name == "SVM":

        model = Pipeline([
            ("variance", VarianceThreshold()),
            ("scaler", StandardScaler()),
            ("classifier", SVC(
                kernel="rbf",
                C=1.0,
                class_weight="balanced"
            ))
        ])

    else:

        model = Pipeline([
            ("variance", VarianceThreshold()),
            ("classifier", RandomForestClassifier(
                n_estimators=200,
                max_depth=8,
                class_weight="balanced",
                random_state=42
            ))
        ])

    scores = cross_validate(
        model,
        X,
        y,
        cv=splits,
        scoring={
            "accuracy": "accuracy",
            "f1_macro": "f1_macro"
        },
        return_train_score=True,
        error_score="raise"
    )

    accuracy = scores["test_accuracy"].mean()
    f1 = scores["test_f1_macro"].mean()
    train = scores["train_accuracy"].mean()

    print("\n" + "=" * 60)
    print("MODEL:", model_name)
    print("FEATURES:", feature_name)
    print("Feature count:", len(columns))

    for i, value in enumerate(
        scores["test_accuracy"], 1
    ):
        print(
            f"Fold {i}: {value * 100:.2f}%"
        )

    print(f"Accuracy: {accuracy * 100:.2f}%")
    print(f"Macro F1: {f1:.4f}")
    print(f"Training: {train * 100:.2f}%")

    summary.append({
        "model": model_name,
        "features": feature_name,
        "accuracy": accuracy,
        "macro_f1": f1,
        "training_accuracy": train
    })


results = pd.DataFrame(summary)

results["generalization_gap"] = (
    results["training_accuracy"]
    - results["accuracy"]
)

results = results.sort_values(
    "macro_f1",
    ascending=False
)

print("\n" + "=" * 60)
print("FINAL COMPARISON")

print(
    results.to_string(
        index=False,
        float_format=lambda value: f"{value:.4f}"
    )
)

output = ROOT / "results/reference_models.csv"

results.to_csv(output, index=False)

print("\nResults saved:", output)
print("EXPERIMENT COMPLETED")
