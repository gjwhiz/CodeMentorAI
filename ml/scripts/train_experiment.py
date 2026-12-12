
import pandas as pd
import numpy as np

from pathlib import Path

from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.dummy import DummyClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import (
    StratifiedGroupKFold,
    cross_validate
)

ROOT = Path(__file__).resolve().parent.parent

df = pd.read_csv(
    ROOT / "data/processed/expanded_features.csv"
)

metadata = [
    "sample_id",
    "problem_id",
    "problem_family",
    "description",
    "source_code",
    "error_type"
]

X = df.drop(columns=metadata)
y = df["error_type"]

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

print("=" * 50)
print("EXPERIMENTAL MODEL TRAINING")

print("Samples:", len(X))
print("Features:", X.shape[1])
print("Classes:", y.nunique())
print("Independent problem groups:", groups.nunique())

cv = StratifiedGroupKFold(
    n_splits=3,
    shuffle=True,
    random_state=42
)

splits = list(cv.split(X, y, groups))

print("\nCROSS-VALIDATION SPLITS")

for i, (train, test) in enumerate(splits, 1):

    train_groups = set(groups.iloc[train])
    test_groups = set(groups.iloc[test])

    assert not train_groups.intersection(test_groups)

    print(f"\nFold {i}")
    print("Training samples:", len(train))
    print("Testing samples:", len(test))
    print("Training classes:", y.iloc[train].nunique())
    print("Testing classes:", y.iloc[test].nunique())
    print("Group overlap:", 0)

models = {
    "Dummy Baseline": DummyClassifier(
        strategy="most_frequent"
    ),

    "Random Forest": RandomForestClassifier(
        n_estimators=200,
        max_depth=8,
        class_weight="balanced",
        random_state=42
    ),

    "SVM": Pipeline([
        ("scaler", StandardScaler()),
        ("classifier", SVC(
            kernel="rbf",
            C=1.0,
            class_weight="balanced"
        ))
    ])
}

scoring = {
    "accuracy": "accuracy",
    "f1_macro": "f1_macro"
}

summary = []

for name, model in models.items():

    print("\n" + "=" * 50)
    print("MODEL:", name)

    scores = cross_validate(
        model,
        X,
        y,
        cv=splits,
        scoring=scoring,
        return_train_score=True,
        error_score="raise"
    )

    accuracy = scores["test_accuracy"]
    f1 = scores["test_f1_macro"]

    train_accuracy = np.mean(
        scores["train_accuracy"]
    )

    for i in range(len(accuracy)):
        print(
            f"Fold {i+1}: "
            f"Accuracy={accuracy[i]:.4f}, "
            f"F1={f1[i]:.4f}"
        )

    print("Mean accuracy:", round(accuracy.mean(), 4))
    print("Accuracy std:", round(accuracy.std(), 4))
    print("Mean macro F1:", round(f1.mean(), 4))
    print("Training accuracy:", round(train_accuracy, 4))

    summary.append({
        "model": name,
        "accuracy": accuracy.mean(),
        "macro_f1": f1.mean(),
        "accuracy_std": accuracy.std(),
        "training_accuracy": train_accuracy
    })

results = pd.DataFrame(summary)

print("\n" + "=" * 50)
print("FINAL MODEL COMPARISON")
print(results.to_string(index=False))

output = ROOT / "results/experimental_models.csv"

results.to_csv(output, index=False)

print("\nResults saved:", output)
print("EXPERIMENT COMPLETED")
