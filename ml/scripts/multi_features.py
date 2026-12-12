
import ast
import json
import pandas as pd

from pathlib import Path
from collections import Counter

from features import extract_features
from reference_features import structural_features
from normalize import normalize_code
from reference_selector import select_reference

ROOT = Path(__file__).resolve().parent.parent

INPUT = ROOT / "data/raw/diverse_dataset.json"
OUTPUT = ROOT / "data/processed/multi_features.csv"

EXECUTION_FEATURES = {
    "passed_tests",
    "failed_tests",
    "pass_ratio",
    "numeric_output_pairs",
    "actual_less_than_expected",
    "actual_greater_than_expected",
    "actual_zero_expected_nonzero",
    "mean_absolute_difference"
}


def build_features(sample):

    student_code = sample["source_code"]

    selected, candidates = select_reference(
        sample["problem_family"],
        student_code
    )

    normalized_student = normalize_code(
        student_code
    )

    normalized_reference = normalize_code(
        selected["source_code"]
    )

    student = extract_features({
        **sample,
        "source_code": normalized_student
    })

    reference = extract_features({
        **sample,
        "source_code": normalized_reference
    })

    row = dict(student)

    for name in student:

        if name in EXECUTION_FEATURES:
            continue

        difference = student[name] - reference[name]

        row["diff_" + name] = difference
        row["absdiff_" + name] = abs(difference)

    row.update(
        structural_features(
            normalized_student,
            normalized_reference
        )
    )

    row["reference_match_score"] = selected["score"]

    row["reference_structural_score"] = (
        selected["structural"]
    )

    row["reference_representation_score"] = (
        selected["representation"]
    )

    row["reference_distribution_score"] = (
        selected["distribution"]
    )

    row["reference_match_margin"] = (
        selected["score"] - candidates[1]["score"]
        if len(candidates) > 1 else 0
    )

    return row, selected


def main():

    dataset = json.loads(INPUT.read_text())

    rows = []
    seen = {}
    duplicates = 0
    conflicts = set()
    invalid = 0
    selection_matches = 0
    origin_available = 0

    print("=" * 60)
    print("MULTI-REFERENCE FEATURE EXTRACTION")

    for index, sample in enumerate(dataset, 1):

        results = sample["test_results"]

        if (
            not results
            or not all(r["executed"] for r in results)
            or all(r["passed"] for r in results)
        ):
            invalid += 1
            continue

        key = (
            sample["problem_family"],
            ast.dump(ast.parse(normalize_code(
                sample["source_code"]
            )))
        )

        if key in seen:

            duplicates += 1

            if seen[key] != sample["error_type"]:
                conflicts.add(key)

            continue

        seen[key] = sample["error_type"]

        row, selected = build_features(sample)

        origin = sample.get("origin_reference_id")

        if origin:

            origin_available += 1

            if origin == selected["reference_id"]:
                selection_matches += 1

        row["sample_id"] = sample["sample_id"]
        row["problem_id"] = sample["problem_id"]
        row["problem_family"] = sample["problem_family"]
        row["description"] = sample["description"]
        row["source_code"] = sample["source_code"]
        row["reference_code"] = selected["source_code"]
        row["selected_reference_id"] = (
            selected["reference_id"]
        )
        row["error_type"] = sample["error_type"]

        rows.append((key, row))

        if index % 50 == 0:

            print(
                f"Processed {index}/{len(dataset)}",
                flush=True
            )

    df = pd.DataFrame([
        row for key, row in rows
        if key not in conflicts
    ])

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

    numeric = df.drop(columns=metadata)

    constants = [
        name for name in numeric.columns
        if numeric[name].nunique() <= 1
    ]

    df.to_csv(OUTPUT, index=False)

    print("\n" + "=" * 60)
    print("FEATURE EXTRACTION COMPLETED")

    print("Input samples:", len(dataset))
    print("Output samples:", len(df))
    print("Invalid samples:", invalid)
    print("Duplicate samples:", duplicates)
    print("Conflicting label groups:", len(conflicts))

    print("\nNumerical features:", len(numeric.columns))
    print("Constant features:", len(constants))
    print("Variable features:",
          len(numeric.columns) - len(constants))

    print("Missing values:", df.isna().sum().sum())

    print("\nREFERENCE SELECTION STATISTICS")

    print("Mean similarity:", round(
        df["reference_match_score"].mean() * 100, 2
    ), "%")

    print("Minimum similarity:", round(
        df["reference_match_score"].min() * 100, 2
    ), "%")

    print("Maximum similarity:", round(
        df["reference_match_score"].max() * 100, 2
    ), "%")

    print(
        "Origin reference matches:",
        selection_matches, "/", origin_available
    )

    if origin_available:

        print("Origin match rate:", round(
            selection_matches / origin_available * 100,
            2
        ), "%")

    print("\nCLASS DISTRIBUTION")
    print(df["error_type"].value_counts())

    print("\nFAMILIES PER ERROR CLASS")

    print(
        df.groupby("error_type")["problem_family"]
        .nunique()
    )

    print("\nSaved to:", OUTPUT)


if __name__ == "__main__":
    main()
