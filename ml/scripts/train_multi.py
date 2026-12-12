
import json
import joblib
import numpy as np
import pandas as pd

from pathlib import Path

from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.dummy import DummyClassifier

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import VarianceThreshold

from sklearn.model_selection import (
    StratifiedGroupKFold,
    cross_validate,
    cross_val_predict
)

from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix
)

from baseline import predict_rule

ROOT = Path(__file__).resolve().parent.parent

df = pd.read_csv(
    ROOT / "data/processed/multi_features.csv"
)

metadata = [
    "sample_id",
    "problem_id",
    "problem_family",
    "description",
    "source_code",
    "reference_code",
    "selected_reference_id",
    "error_type"
]

numeric_columns = [
    c for c in df.columns
    if c not in metadata
]

original_df = pd.read_csv(
    ROOT / "data/processed/expanded_features.csv"
)

original_columns = [
    c for c in original_df.columns
    if c not in metadata
]

difference_columns = [
    c for c in numeric_columns
    if c.startswith("diff_")
    or c.startswith("absdiff_")
]

selection_columns = [
    "reference_match_score",
    "reference_structural_score",
    "reference_representation_score",
    "reference_distribution_score",
    "reference_match_margin"
]

structural_columns = [
    c for c in numeric_columns
    if c not in original_columns
    and c not in difference_columns
    and c not in selection_columns
]

reference_columns = (
    difference_columns
    + structural_columns
    + selection_columns
)

structural_selection = (
    structural_columns
    + selection_columns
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

splits = list(cv.split(df, y, groups))

print("=" * 60)
print("MULTI-REFERENCE MODEL TRAINING")

print("Samples:", len(df))
print("Classes:", y.nunique())
print("Independent groups:", groups.nunique())

print("\nFEATURE SETS")
print("Original:", len(original_columns))
print("Difference:", len(difference_columns))
print("Structural:", len(structural_columns))
print("Selection:", len(selection_columns))
print("Reference only:", len(reference_columns))
print("All features:", len(numeric_columns))

print("\nCROSS-VALIDATION SPLITS")

for i, (train, test) in enumerate(splits, 1):

    overlap = set(groups.iloc[train]) & set(
        groups.iloc[test]
    )

    assert not overlap

    if y.iloc[train].nunique() != len(labels):
        raise RuntimeError(
            f"Fold {i} is missing training classes"
        )

    print(f"\nFold {i}")
    print("Training samples:", len(train))
    print("Testing samples:", len(test))
    print("Training classes:", y.iloc[train].nunique())
    print("Testing classes:", y.iloc[test].nunique())
    print("Group overlap:", len(overlap))


summary = []

rule_predictions = df.apply(
    predict_rule,
    axis=1
)

rule_accuracy = []
rule_f1 = []

for _, test in splits:

    rule_accuracy.append(
        accuracy_score(
            y.iloc[test],
            rule_predictions.iloc[test]
        )
    )

    rule_f1.append(
        f1_score(
            y.iloc[test],
            rule_predictions.iloc[test],
            labels=labels,
            average="macro",
            zero_division=0
        )
    )

summary.append({
    "model": "Rule Based",
    "features": "Structural Rules",
    "accuracy": np.mean(rule_accuracy),
    "macro_f1": np.mean(rule_f1),
    "training_accuracy": np.nan
})


def make_model(name):

    if name == "Dummy":

        return DummyClassifier(
            strategy="most_frequent"
        )

    if name == "Random Forest":

        return Pipeline([
            ("variance", VarianceThreshold()),
            ("classifier", RandomForestClassifier(
                n_estimators=300,
                max_depth=8,
                min_samples_leaf=2,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1
            ))
        ])

    return Pipeline([
        ("variance", VarianceThreshold()),
        ("scaler", StandardScaler()),
        ("classifier", SVC(
            kernel="rbf",
            C=1.0,
            class_weight="balanced"
        ))
    ])


experiments = [
    ("Dummy", "Original", original_columns),

    ("Random Forest", "Structural",
     structural_columns),

    ("Random Forest", "Structural + Selection",
     structural_selection),

    ("Random Forest", "Reference Only",
     reference_columns),

    ("Random Forest", "All Features",
     numeric_columns),

    ("SVM", "Structural + Selection",
     structural_selection),

    ("SVM", "Reference Only",
     reference_columns),

    ("SVM", "All Features",
     numeric_columns)
]

best_f1 = -1
best_name = None
best_features = None
best_columns = None

best_rf_f1 = -1
best_rf_columns = None

for model_name, feature_name, columns in experiments:

    model = make_model(model_name)

    scores = cross_validate(
        model,
        df[columns],
        y,
        cv=splits,
        scoring={
            "accuracy": "accuracy",
            "macro_f1": "f1_macro"
        },
        return_train_score=True,
        error_score="raise"
    )

    accuracy = scores["test_accuracy"].mean()
    macro_f1 = scores["test_macro_f1"].mean()
    training = scores["train_accuracy"].mean()

    print("\n" + "=" * 60)
    print("MODEL:", model_name)
    print("FEATURES:", feature_name)

    for i, value in enumerate(
        scores["test_accuracy"], 1
    ):
        print(f"Fold {i}: {value * 100:.2f}%")

    print(f"Accuracy: {accuracy * 100:.2f}%")
    print(f"Macro F1: {macro_f1:.4f}")
    print(f"Training: {training * 100:.2f}%")

    summary.append({
        "model": model_name,
        "features": feature_name,
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "training_accuracy": training
    })

    if model_name != "Dummy" and macro_f1 > best_f1:

        best_f1 = macro_f1
        best_name = model_name
        best_features = feature_name
        best_columns = columns

    if (
        model_name == "Random Forest"
        and macro_f1 > best_rf_f1
    ):

        best_rf_f1 = macro_f1
        best_rf_columns = columns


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
print("FINAL MODEL COMPARISON")

print(
    results.to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

print("\nBEST ML CONFIGURATION")
print("Model:", best_name)
print("Features:", best_features)

best_model = make_model(best_name)

predictions = cross_val_predict(
    best_model,
    df[best_columns],
    y,
    cv=splits,
    method="predict"
)

print("\nOUT-OF-FOLD CLASSIFICATION REPORT")

print(classification_report(
    y,
    predictions,
    labels=labels,
    zero_division=0
))

print("\nCONFUSION MATRIX")

matrix = pd.DataFrame(
    confusion_matrix(
        y,
        predictions,
        labels=labels
    ),
    index=labels,
    columns=labels
)

print(matrix.to_string())


print("\n" + "=" * 60)
print("RANDOM FOREST ABSTENTION EXPERIMENT")

rf = make_model("Random Forest")

probabilities = cross_val_predict(
    rf,
    df[best_rf_columns],
    y,
    cv=splits,
    method="predict_proba"
)

rf_predictions = np.array(labels)[
    probabilities.argmax(axis=1)
]

confidence = probabilities.max(axis=1)

similarity = df[
    "reference_match_score"
].to_numpy()

actual = y.to_numpy()

for threshold in [0.5, 0.6, 0.7, 0.8, 0.9]:

    accepted = (
        (confidence >= threshold)
        & (similarity >= 0.85)
    )

    count = accepted.sum()
    coverage = count / len(df)

    accuracy = (
        accuracy_score(
            actual[accepted],
            rf_predictions[accepted]
        )
        if count else float("nan")
    )

    print(
        f"Threshold={threshold:.2f} | "
        f"Accepted={count}/{len(df)} | "
        f"Coverage={coverage * 100:.2f}% | "
        f"Accuracy={accuracy * 100:.2f}%"
    )


best_model.fit(df[best_columns], y)

joblib.dump(
    best_model,
    ROOT / "models/multi_candidate.joblib"
)

(ROOT / "models/multi_candidate_features.json").write_text(
    json.dumps({
        "model": best_name,
        "features": best_features,
        "columns": best_columns,
        "status": "experimental"
    }, indent=2)
)

results.to_csv(
    ROOT / "results/multi_models.csv",
    index=False
)

matrix.to_csv(
    ROOT / "results/multi_confusion_matrix.csv"
)

print("\nEXPERIMENT COMPLETED")
print("Experimental model saved.")
print("Independent validation still required.")
