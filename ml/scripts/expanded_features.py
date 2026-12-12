
import ast
import json
import math
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INPUT = ROOT / "data/raw/expanded_dataset.json"
OUTPUT = ROOT / "data/processed/expanded_features.csv"

NODE_TYPES = [
    "Assign", "AugAssign", "For", "While",
    "If", "Compare", "BinOp", "UnaryOp",
    "Call", "Return", "Break", "Continue",
    "FunctionDef", "Subscript", "BoolOp",
    "Add", "Sub", "Mult", "Div", "FloorDiv",
    "Mod", "Pow", "Eq", "NotEq", "Gt",
    "GtE", "Lt", "LtE", "And", "Or"
]


def extract_features(sample):
    code = sample["source_code"]
    tree = ast.parse(code)

    nodes = list(ast.walk(tree))

    features = {}

    features["line_count"] = len(
        [line for line in code.splitlines()
         if line.strip()]
    )

    features["code_length"] = len(code)
    features["ast_node_count"] = len(nodes)

    features["variable_count"] = len({
        node.id for node in nodes
        if isinstance(node, ast.Name)
        and isinstance(node.ctx, ast.Store)
    })

    for node_type in NODE_TYPES:
        features["ast_" + node_type] = sum(
            type(node).__name__ == node_type
            for node in nodes
        )

    features["zero_initializations"] = 0
    features["one_initializations"] = 0
    features["range_calls"] = 0
    features["print_calls"] = 0
    features["input_calls"] = 0

    for node in nodes:

        if isinstance(node, ast.Assign):
            value = node.value

            if isinstance(value, ast.Constant):
                if type(value.value) == int:

                    if value.value == 0:
                        features[
                            "zero_initializations"
                        ] += 1

                    elif value.value == 1:
                        features[
                            "one_initializations"
                        ] += 1

        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):

                name = node.func.id

                if name in ["range", "print", "input"]:
                    features[name + "_calls"] += 1

    results = sample["test_results"]

    passed = sum(r["passed"] for r in results)
    failed = len(results) - passed

    features["passed_tests"] = passed
    features["failed_tests"] = failed

    features["pass_ratio"] = (
        passed / len(results) if results else 0
    )

    features["numeric_output_pairs"] = 0
    features["actual_less_than_expected"] = 0
    features["actual_greater_than_expected"] = 0
    features["actual_zero_expected_nonzero"] = 0

    differences = []

    for result in results:

        if result["passed"]:
            continue

        try:
            expected = float(result["expected"])
            actual = float(result["actual"])

        except (ValueError, TypeError):
            continue

        if not (
            math.isfinite(expected)
            and math.isfinite(actual)
        ):
            continue

        features["numeric_output_pairs"] += 1

        if actual < expected:
            features[
                "actual_less_than_expected"
            ] += 1

        elif actual > expected:
            features[
                "actual_greater_than_expected"
            ] += 1

        if actual == 0 and expected != 0:
            features[
                "actual_zero_expected_nonzero"
            ] += 1

        differences.append(abs(expected - actual))

    features["mean_absolute_difference"] = (
        sum(differences) / len(differences)
        if differences else 0
    )

    return features


def main():

    with open(INPUT) as file:
        dataset = json.load(file)

    rows = []

    for sample in dataset:

        features = extract_features(sample)

        features["sample_id"] = sample["sample_id"]
        features["problem_id"] = sample["problem_id"]
        features["problem_family"] = sample["problem_family"]
        features["description"] = sample["description"]
        features["source_code"] = sample["source_code"]
        features["error_type"] = sample["error_type"]

        rows.append(features)

    df = pd.DataFrame(rows)

    OUTPUT.parent.mkdir(
        parents=True, exist_ok=True
    )

    df.to_csv(OUTPUT, index=False)

    metadata = [
        "sample_id", "problem_id", "problem_family",
        "description", "source_code", "error_type"
    ]

    numeric = df.drop(columns=metadata)

    print("=" * 50)
    print("FEATURE EXTRACTION COMPLETED")
    print("Samples:", len(df))
    print("Total columns:", len(df.columns))
    print("Numerical features:", len(numeric.columns))
    print("Missing values:", df.isna().sum().sum())

    print("\nExtracted numerical features:")

    for i, name in enumerate(numeric.columns, 1):
        print(f"{i}. {name}")

    print("\nFirst sample:")
    print(numeric.iloc[0].to_string())

    print("\nClass distribution:")
    print(df["error_type"].value_counts())

    print("\nSaved to:", OUTPUT)


if __name__ == "__main__":
    main()
