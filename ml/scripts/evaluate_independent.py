
import sys
import json
import hashlib
import joblib
import pandas as pd
import urllib.request

from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix
)

ROOT = Path(__file__).resolve().parent.parent
FROZEN = ROOT / "models/frozen_v1"

API = "http://localhost:2000/api/v2/execute"

# Verify frozen artifacts before evaluation

for line in (FROZEN / "SHA256SUMS").read_text().splitlines():

    digest, filename = line.split(maxsplit=1)

    path = FROZEN / filename.strip()

    actual = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    if actual != digest:
        raise RuntimeError(
            f"Frozen artifact changed: {filename}"
        )

# Use archived feature extraction scripts

sys.path.insert(0, str(FROZEN / "scripts"))

import types

reference_selector = types.ModuleType("reference_selector")

path = FROZEN / "scripts/reference_selector.py"

source = path.read_text().replace(
    "data/raw/multi_references.json",
    "data/multi_references.json"
)

reference_selector.__file__ = str(path)

sys.modules["reference_selector"] = reference_selector

exec(
    compile(source, str(path), "exec"),
    reference_selector.__dict__
)

# Load new assignment references without
# modifying the archived reference collection

problems = json.loads(
    (ROOT / "validation/references/problems.json")
    .read_text()
)

reference_selector.REFERENCES = problems

from multi_features import build_features
from baseline import predict_rule


model = joblib.load(
    FROZEN / "multi_candidate.joblib"
)

features_config = json.loads(
    (FROZEN / "multi_candidate_features.json")
    .read_text()
)

config = json.loads(
    (FROZEN / "diagnostic_config.json")
    .read_text()
)

columns = features_config["columns"]

CATEGORY_MAP = config["category_map"]

THRESHOLD = config["prediction_threshold"]

MIN_SIMILARITY = config[
    "reference_similarity_threshold"
]

LABELS = sorted(set(CATEGORY_MAP.values()))

submissions = json.loads(
    (ROOT / "validation/submissions/submissions.json")
    .read_text()
)


def execute(code, stdin):

    payload = {
        "language": "python",
        "version": "3.12.0",
        "files": [{
            "name": "main.py",
            "content": code
        }],
        "stdin": stdin + "\n",
        "run_timeout": 2000,
        "run_memory_limit": 128 * 1024 * 1024
    }

    request = urllib.request.Request(
        API,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json"
        }
    )

    with urllib.request.urlopen(
        request, timeout=30
    ) as response:

        return json.loads(response.read())["run"]


def evaluate(family, code):

    results = []

    for test in problems[family]["tests"]:

        run = execute(code, test["input"])

        actual = run["stdout"].strip()
        expected = test["expected"].strip()

        executed = (
            run["code"] == 0
            and run["signal"] is None
            and run.get("status") is None
        )

        results.append({
            "input": test["input"],
            "expected": expected,
            "actual": actual,
            "executed": executed,
            "passed": executed and actual == expected,
            "stderr": run["stderr"]
        })

    return results


def percentage(numerator, denominator):

    if denominator == 0:
        return float("nan")

    return round(
        numerator / denominator * 100, 2
    )


def main():

    records = []

    print("=" * 60)
    print("FROZEN MODEL BENCHMARK EVALUATION")

    print("Model:", features_config["model"])
    print("Feature set:", features_config["features"])
    print("Features:", len(columns))
    print("Submissions:", len(submissions))
    print("Prediction threshold:", THRESHOLD)
    print("Similarity threshold:", MIN_SIMILARITY)

    for index, sample in enumerate(submissions, 1):

        family = sample["problem_family"]
        code = sample["source_code"]
        expected = sample["expected_category"]

        results = evaluate(family, code)

        passed = sum(r["passed"] for r in results)
        total = len(results)

        record = {
            "submission_id": sample["submission_id"],
            "problem_family": family,
            "expected": expected,
            "annotation": sample["annotation"],
            "tests_passed": passed,
            "total_tests": total,
            "valid": True,
            "invalid_reason": "",
            "raw_prediction": "",
            "prediction": "",
            "rule_prediction": "",
            "prediction_score": None,
            "reference_similarity": None,
            "selected_reference": "",
            "displayed_diagnosis": "",
            "accepted": False
        }

        print(
            f"\n[{index}/{len(submissions)}]",
            family,
            "| Expected:", expected,
            "| Tests:", f"{passed}/{total}"
        )

        if not all(r["executed"] for r in results):

            record["valid"] = False
            record["invalid_reason"] = "execution_error"
            record["displayed_diagnosis"] = "execution_error"

        elif passed == total:

            record["displayed_diagnosis"] = "correct"

            if expected != "correct":

                record["valid"] = False
                record["invalid_reason"] = (
                    "erroneous_sample_passed_all_tests"
                )

        elif expected == "correct":

            record["valid"] = False
            record["invalid_reason"] = (
                "correct_sample_failed_tests"
            )

        else:

            feature_row, reference = build_features({
                "problem_family": family,
                "source_code": code,
                "test_results": results
            })

            X = pd.DataFrame(
                [feature_row]
            )[columns]

            raw_prediction = model.predict(X)[0]

            prediction = CATEGORY_MAP.get(
                raw_prediction,
                "unknown"
            )

            score = float(
                model.predict_proba(X).max()
            )

            similarity = reference["score"]

            rule = CATEGORY_MAP.get(
                predict_rule(feature_row),
                "unknown"
            )

            accepted = (
                score >= THRESHOLD
                and similarity >= MIN_SIMILARITY
                and prediction != "unknown"
            )

            displayed = (
                prediction if accepted else "unknown"
            )

            record.update({
                "raw_prediction": raw_prediction,
                "prediction": prediction,
                "rule_prediction": rule,
                "prediction_score": score,
                "reference_similarity": similarity,
                "selected_reference":
                    reference["reference_id"],
                "displayed_diagnosis": displayed,
                "accepted": accepted
            })

        records.append(record)

        print(
            "Displayed:",
            record["displayed_diagnosis"]
        )

        if not record["valid"]:
            print(
                "INVALID:",
                record["invalid_reason"]
            )

    df = pd.DataFrame(records)

    valid = df[df["valid"]]

    supported = valid[
        valid["expected"].isin(LABELS)
    ]

    supported_all = df[
        df["expected"].isin(LABELS)
    ]

    unknown = valid[
        valid["expected"] == "unknown"
    ]

    unknown_all = df[
        df["expected"] == "unknown"
    ]

    correct = df[
        df["expected"] == "correct"
    ]

    accepted = supported[
        supported["accepted"]
    ]

    all_displayed = valid[
        valid["accepted"]
    ]

    correct_count = (
        (correct["displayed_diagnosis"] == "correct")
        & correct["valid"]
    ).sum()

    unknown_rejected = (
        unknown["displayed_diagnosis"] == "unknown"
    ).sum()

    accepted_correct = (
        accepted["expected"]
        == accepted["displayed_diagnosis"]
    ).sum()

    all_displayed_correct = (
        all_displayed["expected"]
        == all_displayed["displayed_diagnosis"]
    ).sum()

    accuracy = (
        accuracy_score(
            supported["expected"],
            supported["prediction"]
        ) * 100
        if len(supported) else float("nan")
    )

    macro_f1 = (
        f1_score(
            supported["expected"],
            supported["prediction"],
            labels=LABELS,
            average="macro",
            zero_division=0
        )
        if len(supported) else float("nan")
    )

    rule_accuracy = (
        accuracy_score(
            supported["expected"],
            supported["rule_prediction"]
        ) * 100
        if len(supported) else float("nan")
    )

    coverage = percentage(
        len(accepted),
        len(supported_all)
    )

    accepted_accuracy = percentage(
        accepted_correct,
        len(accepted)
    )

    overall_display_accuracy = percentage(
        all_displayed_correct,
        len(all_displayed)
    )

    unknown_rejection = percentage(
        unknown_rejected,
        len(unknown_all)
    )

    invalid_count = len(df) - len(valid)

    print("\n" + "=" * 60)
    print("FINAL BENCHMARK RESULTS")

    print("Total submissions:", len(df))
    print("Valid submissions:", len(valid))
    print("Invalid submissions:", invalid_count)

    print("\nSUPPORTED LOGICAL ERRORS")

    print("Valid supported samples:",
          len(supported), "/", len(supported_all))

    print(f"ML accuracy: {accuracy:.2f}%")
    print(f"Rule accuracy: {rule_accuracy:.2f}%")
    print(f"Macro F1: {macro_f1:.4f}")

    print("\nDIAGNOSTIC FILTERING")

    print("Accepted supported diagnoses:",
          len(accepted), "/", len(supported_all))

    print("Correct accepted diagnoses:",
          accepted_correct)

    print(f"Diagnostic coverage: {coverage:.2f}%")

    print(
        f"Supported accepted accuracy: "
        f"{accepted_accuracy:.2f}%"
    )

    print(
        f"Overall displayed diagnosis accuracy: "
        f"{overall_display_accuracy:.2f}%"
    )

    print("\nCORRECT SUBMISSIONS")

    print("Correct solutions accepted:",
          correct_count, "/", len(correct))

    print("\nUNSUPPORTED ERRORS")

    print("Valid unsupported samples:",
          len(unknown), "/", len(unknown_all))

    print("Unknown fallback:",
          unknown_rejected, "/", len(unknown_all))

    print(
        f"Unsupported rejection rate: "
        f"{unknown_rejection:.2f}%"
    )

    print("\nCLASSIFICATION REPORT")

    if len(supported):

        print(classification_report(
            supported["expected"],
            supported["prediction"],
            labels=LABELS,
            zero_division=0
        ))

    print("\nINVALID BENCHMARK SUBMISSIONS")

    print(df.loc[~df["valid"], [
        "submission_id",
        "problem_family",
        "expected",
        "invalid_reason"
    ]].to_string(index=False))

    print("\nACCEPTANCE CRITERIA")

    checks = {
        "Benchmark validity": invalid_count == 0,
        "Classification accuracy >= 80%":
            accuracy >= 80,
        "Macro F1 >= 0.75":
            macro_f1 >= 0.75,
        "Displayed accuracy >= 90%":
            overall_display_accuracy >= 90,
        "Diagnostic coverage >= 70%":
            coverage >= 70,
        "Correct submissions 10/10":
            correct_count == 10,
        "Unknown rejection >= 80%":
            unknown_rejection >= 80
    }

    for name, passed in checks.items():

        print(
            name + ":",
            "PASS" if passed else "FAIL"
        )

    print(
        "\nFINAL DECISION:",
        "BENCHMARK TARGETS MET"
        if all(checks.values())
        else "BENCHMARK TARGETS NOT FULLY MET"
    )

    output = ROOT / "results/independent"

    output.mkdir(parents=True, exist_ok=True)

    df.to_csv(
        output / "benchmark_results.csv",
        index=False
    )

    if len(supported):

        matrix = pd.DataFrame(
            confusion_matrix(
                supported["expected"],
                supported["prediction"],
                labels=LABELS
            ),
            index=LABELS,
            columns=LABELS
        )

        matrix.to_csv(
            output / "confusion_matrix.csv"
        )

    print("\nResults saved to:", output)


if __name__ == "__main__":
    main()
