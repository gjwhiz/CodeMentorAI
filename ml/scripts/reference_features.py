
import ast
import json
import pandas as pd

from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher

from features import extract_features

ROOT = Path(__file__).resolve().parent.parent

INPUT = ROOT / "data/raw/reference_dataset.json"
OUTPUT = ROOT / "data/processed/reference_features.csv"


def ast_sequence(tree):
    return [
        type(node).__name__
        for node in ast.walk(tree)
    ]


def similarity(first, second):
    return SequenceMatcher(
        None,
        first,
        second,
        autojunk=False
    ).ratio()


def compare_counters(first, second):
    added = sum((second - first).values())
    removed = sum((first - second).values())

    return added, removed


def get_operators(tree, operator_types):
    return Counter(
        type(node).__name__
        for node in ast.walk(tree)
        if isinstance(node, operator_types)
    )


def get_constants(tree):
    return Counter(
        repr(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
    )


def get_structures(tree, node_type):
    return Counter(
        ast.dump(node, include_attributes=False)
        for node in ast.walk(tree)
        if isinstance(node, node_type)
    )


def get_print_arguments(tree):
    arguments = []

    for node in ast.walk(tree):

        if isinstance(node, ast.Call):

            if isinstance(node.func, ast.Name):

                if node.func.id == "print":

                    arguments.append(
                        tuple(
                            ast.dump(arg)
                            for arg in node.args
                        )
                    )

    return Counter(arguments)


def structural_features(student_code, reference_code):

    student = ast.parse(student_code)
    reference = ast.parse(reference_code)

    features = {}

    features["ast_similarity"] = similarity(
        ast_sequence(reference),
        ast_sequence(student)
    )

    features["source_similarity"] = similarity(
        ast.dump(reference),
        ast.dump(student)
    )

    reference_nodes = Counter(
        ast_sequence(reference)
    )

    student_nodes = Counter(
        ast_sequence(student)
    )

    added, removed = compare_counters(
        reference_nodes,
        student_nodes
    )

    features["ast_nodes_added"] = added
    features["ast_nodes_removed"] = removed

    operator_groups = {
        "arithmetic": ast.operator,
        "comparison": ast.cmpop,
        "boolean": ast.boolop,
        "unary": ast.unaryop
    }

    for name, operator_type in operator_groups.items():

        reference_ops = get_operators(
            reference, operator_type
        )

        student_ops = get_operators(
            student, operator_type
        )

        added, removed = compare_counters(
            reference_ops,
            student_ops
        )

        features[name + "_operators_added"] = added
        features[name + "_operators_removed"] = removed

    added, removed = compare_counters(
        get_constants(reference),
        get_constants(student)
    )

    features["constants_added"] = added
    features["constants_removed"] = removed

    structures = {
        "assignment": ast.Assign,
        "augmented_assignment": ast.AugAssign,
        "for_loop": ast.For,
        "while_loop": ast.While,
        "condition": ast.If,
        "comparison": ast.Compare,
        "return": ast.Return,
        "binary_expression": ast.BinOp
    }

    for name, node_type in structures.items():

        added, removed = compare_counters(
            get_structures(reference, node_type),
            get_structures(student, node_type)
        )

        features[name + "_structures_added"] = added
        features[name + "_structures_removed"] = removed

    added, removed = compare_counters(
        get_print_arguments(reference),
        get_print_arguments(student)
    )

    features["print_arguments_added"] = added
    features["print_arguments_removed"] = removed

    student_lines = len(student_code.splitlines())
    reference_lines = len(reference_code.splitlines())

    features["line_difference"] = (
        student_lines - reference_lines
    )

    features["absolute_line_difference"] = abs(
        student_lines - reference_lines
    )

    return features


def main():

    dataset = json.loads(INPUT.read_text())

    rows = []

    for sample in dataset:

        student_features = extract_features(sample)

        reference_sample = {
            **sample,
            "source_code": sample["reference_code"]
        }

        reference_values = extract_features(
            reference_sample
        )

        row = dict(student_features)

        execution_features = {
            "passed_tests",
            "failed_tests",
            "pass_ratio",
            "numeric_output_pairs",
            "actual_less_than_expected",
            "actual_greater_than_expected",
            "actual_zero_expected_nonzero",
            "mean_absolute_difference"
        }

        for name in student_features:

            if name in execution_features:
                continue

            difference = (
                student_features[name]
                - reference_values[name]
            )

            row["diff_" + name] = difference

            row["absdiff_" + name] = abs(
                difference
            )

        row.update(
            structural_features(
                sample["source_code"],
                sample["reference_code"]
            )
        )

        row["sample_id"] = sample["sample_id"]
        row["problem_id"] = sample["problem_id"]
        row["problem_family"] = sample["problem_family"]
        row["description"] = sample["description"]
        row["source_code"] = sample["source_code"]
        row["reference_code"] = sample["reference_code"]
        row["error_type"] = sample["error_type"]

        rows.append(row)

    df = pd.DataFrame(rows)

    df.to_csv(OUTPUT, index=False)

    metadata = [
        "sample_id",
        "problem_id",
        "problem_family",
        "description",
        "source_code",
        "reference_code",
        "error_type"
    ]

    numeric = df.drop(columns=metadata)

    constant = [
        column
        for column in numeric.columns
        if numeric[column].nunique() <= 1
    ]

    print("=" * 60)
    print("REFERENCE FEATURE EXTRACTION COMPLETED")

    print("Samples:", len(df))
    print("Total columns:", len(df.columns))
    print("Numerical features:", len(numeric.columns))
    print("Constant features:", len(constant))
    print("Variable features:",
          len(numeric.columns) - len(constant))
    print("Missing values:", df.isna().sum().sum())

    print("\nFIRST SAMPLE")

    print("\nStudent code:")
    print(df.iloc[0]["source_code"])

    print("\nReference code:")
    print(df.iloc[0]["reference_code"])

    print("\nNon-zero comparison features:")

    for name in numeric.columns:

        if name in student_features:
            continue

        value = numeric.iloc[0][name]

        if value != 0:
            print(name, ":", round(value, 4))

    print("\nError label:", df.iloc[0]["error_type"])

    print("\nClass distribution:")
    print(df["error_type"].value_counts())

    print("\nSaved to:", OUTPUT)


if __name__ == "__main__":
    main()
