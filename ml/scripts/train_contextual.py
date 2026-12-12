
import pandas as pd
import numpy as np

from pathlib import Path
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier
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

numeric_columns = [
    c for c in df.columns
    if c not in metadata
]

X = df[
    numeric_columns +
    ["source_code", "description"]
]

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

cv = StratifiedGroupKFold(
    n_splits=3,
    shuffle=True,
    random_state=42
)

splits = list(cv.split(X, y, groups))


def build_preprocessor(use_code, use_context):

    transformers = [
        (
            "numeric",
            StandardScaler(),
            numeric_columns
        )
    ]

    if use_code:

        transformers.append((
            "code",
            TfidfVectorizer(
                analyzer="char",
                ngram_range=(2, 4),
                max_features=1000,
                lowercase=False,
                sublinear_tf=True
            ),
            "source_code"
        ))

    if use_context:

        transformers.append((
            "context",
            TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=500,
                sublinear_tf=True
            ),
            "description"
        ))

    return ColumnTransformer(transformers)


experiments = [
    ("Numerical Only", False, False),
    ("Numerical + Code", True, False),
    ("Numerical + Context", False, True),
    ("Combined Features", True, True)
]

results = []

print("=" * 60)
print("CONTEXTUAL MODEL EXPERIMENT")
print("Samples:", len(df))
print("Problem groups:", groups.nunique())

for name, use_code, use_context in experiments:

    models = {
        "SVM": SVC(
            kernel="rbf",
            C=1.0,
            class_weight="balanced"
        ),

        "Random Forest": RandomForestClassifier(
            n_estimators=200,
            max_depth=8,
            class_weight="balanced",
            random_state=42
        )
    }

    for model_name, classifier in models.items():

        pipeline = Pipeline([
            (
                "features",
                build_preprocessor(
                    use_code,
                    use_context
                )
            ),
            ("classifier", classifier)
        ])

        scores = cross_validate(
            pipeline,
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
        print("Features:", name)
        print("Model:", model_name)

        for i, value in enumerate(
            scores["test_accuracy"], 1
        ):
            print(
                f"Fold {i}: {value * 100:.2f}%"
            )

        print(f"Accuracy: {accuracy * 100:.2f}%")
        print(f"Macro F1: {f1:.4f}")
        print(f"Training: {train * 100:.2f}%")

        results.append({
            "features": name,
            "model": model_name,
            "accuracy": accuracy,
            "macro_f1": f1,
            "training_accuracy": train,
            "generalization_gap": train - accuracy
        })


summary = pd.DataFrame(results)

summary = summary.sort_values(
    "macro_f1",
    ascending=False
)

print("\n" + "=" * 60)
print("FINAL COMPARISON")

print(
    summary.to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)

output = ROOT / "results/contextual_models.csv"

summary.to_csv(output, index=False)

print("\nResults saved:", output)
print("EXPERIMENT COMPLETED")
