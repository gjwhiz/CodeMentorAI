
import pandas as pd
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

df = pd.read_csv(
    ROOT / "data/processed/pilot_features.csv"
)

with open(ROOT / "data/raw/pilot_dataset.json") as f:
    raw = json.load(f)

metadata = [
    "sample_id",
    "problem_id",
    "problem_family",
    "description",
    "source_code",
    "error_type"
]

X = df.drop(columns=metadata)

print("=" * 50)
print("DATASET QUALITY AUDIT")

print("\n1. BASIC STATISTICS")
print("Samples:", len(df))
print("Features:", len(X.columns))
print("Classes:", df["error_type"].nunique())
print("Problem families:", df["problem_family"].nunique())
print("Missing values:", df.isna().sum().sum())

print("\n2. CONSTANT FEATURES")

constant = [
    column for column in X.columns
    if X[column].nunique() <= 1
]

for column in constant:
    print(column, "=", X[column].iloc[0])

print("Constant features:", len(constant))
print("Variable features:", len(X.columns) - len(constant))

print("\n3. DUPLICATE SAMPLES")

duplicates = df.duplicated(
    subset=["problem_id", "source_code"]
).sum()

print("Duplicate samples:", duplicates)

print("\n4. CLASS DISTRIBUTION")
print(df["error_type"].value_counts())

print("\n5. CLASS COVERAGE BY PROBLEM FAMILY")

coverage = pd.crosstab(
    df["problem_family"],
    df["error_type"]
)

print(coverage.to_string())

print("\n6. DISTINCT FAMILIES PER CLASS")

print(
    df.groupby("error_type")["problem_family"]
    .nunique()
)

print("\n7. TEST CASE VALIDATION")

invalid = []

for sample in raw:

    results = sample["test_results"]

    passed = sum(r["passed"] for r in results)
    failed = len(results) - passed

    if not results:
        invalid.append(sample["sample_id"])
        continue

    if passed != sample["passed_tests"]:
        invalid.append(sample["sample_id"])

    elif failed != sample["failed_tests"]:
        invalid.append(sample["sample_id"])

    elif failed == 0:
        invalid.append(sample["sample_id"])

    elif not all(r["executed"] for r in results):
        invalid.append(sample["sample_id"])

print("Invalid samples:", len(invalid))
print("Invalid sample IDs:", invalid)

print("\n8. FEATURE CORRELATION")

variable = X.drop(columns=constant)
correlation = variable.corr()

for i, first in enumerate(correlation.columns):
    for second in correlation.columns[i + 1:]:

        value = correlation.loc[first, second]

        if abs(value) >= 0.95:
            print(
                first,
                "<->",
                second,
                round(value, 3)
            )

print("\n" + "=" * 50)
print("AUDIT COMPLETED")
