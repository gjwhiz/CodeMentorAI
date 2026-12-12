
import ast
import json
import joblib
import pandas as pd
import urllib.request

from pathlib import Path
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score
)

from multi_features import build_features
from baseline import predict_rule

ROOT = Path(__file__).resolve().parent.parent

API = "http://localhost:2000/api/v2/execute"

model = joblib.load(
    ROOT / "models/multi_candidate.joblib"
)

config = json.loads(
    (ROOT / "models/multi_candidate_features.json").read_text()
)

columns = config["columns"]

dataset = json.loads(
    (ROOT / "data/raw/diverse_dataset.json").read_text()
)

THRESHOLD = 0.70
MIN_SIMILARITY = 0.85


def load_challenges():

    path = ROOT / "scripts/challenge_test.py"

    tree = ast.parse(path.read_text())

    for node in tree.body:

        if isinstance(node, ast.Assign):

            for target in node.targets:

                if (
                    isinstance(target, ast.Name)
                    and target.id == "CHALLENGES"
                ):

                    return ast.literal_eval(node.value)

    raise RuntimeError("Challenge dataset not found")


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
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(
        request, timeout=30
    ) as response:

        return json.loads(response.read())["run"]


def evaluate(family, code):

    original = next(
        sample for sample in dataset
        if sample["problem_family"] == family
    )

    results = []

    for test in original["test_results"]:

        run = execute(code, test["input"])

        actual = run["stdout"].strip()

        executed = (
            run["code"] == 0
            and run["signal"] is None
            and run["status"] is None
        )

        results.append({
            "input": test["input"],
            "expected": test["expected"],
            "actual": actual,
            "executed": executed,
            "passed": (
                executed
                and actual == test["expected"]
            ),
            "stderr": run["stderr"]
        })

    return results


def main():

    challenges = load_challenges()

    actual_labels = []
    predictions = []
    rule_predictions = []

    accepted_actual = []
    accepted_predictions = []

    correct_total = 0
    correct_accepted = 0
    invalid = 0

    records = []

    print("=" * 60)
    print("MULTI-REFERENCE CHALLENGE RETEST")
    print("Model:", config["model"])
    print("Feature set:", config["features"])
    print("Input features:", len(columns))

    for family, label, code in challenges:

        results = evaluate(family, code)

        passed = sum(r["passed"] for r in results)

        print("\n" + "=" * 50)
        print("Problem:", family)
        print("Expected label:", label)
        print("Tests passed:", passed, "/", len(results))

        if not all(r["executed"] for r in results):

            invalid += 1
            print("Invalid: Execution error")
            continue

        if label == "correct":

            correct_total += 1

            if passed == len(results):

                correct_accepted += 1
                print("Correct: ML bypassed")

            else:

                invalid += 1
                print("Correct sample failed tests")

            continue

        if passed == len(results):

            invalid += 1
            print("Invalid: All tests passed")
            continue

        sample = {
            "problem_family": family,
            "source_code": code,
            "test_results": results
        }

        features, reference = build_features(sample)

        X = pd.DataFrame([features])[columns]

        prediction = model.predict(X)[0]

        probability = float(
            model.predict_proba(X).max()
        )

        similarity = reference["score"]

        rule = predict_rule(features)

        accepted = (
            probability >= THRESHOLD
            and similarity >= MIN_SIMILARITY
        )

        actual_labels.append(label)
        predictions.append(prediction)
        rule_predictions.append(rule)

        if accepted:

            accepted_actual.append(label)
            accepted_predictions.append(prediction)

        print("Selected reference:", reference["reference_id"])
        print("Reference similarity:", round(similarity, 4))
        print("ML prediction:", prediction)
        print("Prediction score:", round(probability, 4))
        print("Rule prediction:", rule)

        print(
            "Displayed diagnosis:",
            prediction if accepted else "unknown"
        )

        print(
            "Classification:",
            "PASS" if prediction == label else "FAIL"
        )

        records.append({
            "problem": family,
            "expected": label,
            "prediction": prediction,
            "rule_prediction": rule,
            "prediction_score": probability,
            "reference_similarity": similarity,
            "accepted": accepted
        })

    total = len(actual_labels)

    print("\n" + "=" * 60)
    print("FINAL RETEST RESULTS")
    print("Valid erroneous samples:", total)
    print("Invalid samples:", invalid)

    if total:

        print("ML accuracy:", round(
            accuracy_score(actual_labels, predictions) * 100,
            2
        ), "%")

        print("Rule accuracy:", round(
            accuracy_score(actual_labels, rule_predictions) * 100,
            2
        ), "%")

        print("Macro F1:", round(
            f1_score(
                actual_labels,
                predictions,
                average="macro",
                zero_division=0
            ), 4
        ))

        print("\nABSTENTION RESULTS")

        print(
            "Accepted diagnoses:",
            len(accepted_actual), "/", total
        )

        print("Coverage:", round(
            len(accepted_actual) / total * 100,
            2
        ), "%")

        if accepted_actual:

            print("Accepted accuracy:", round(
                accuracy_score(
                    accepted_actual,
                    accepted_predictions
                ) * 100, 2
            ), "%")

        else:

            print("Accepted accuracy: N/A")

        print("\nCLASSIFICATION REPORT")

        print(classification_report(
            actual_labels,
            predictions,
            zero_division=0
        ))

    print(
        "Correct submissions accepted:",
        f"{correct_accepted}/{correct_total}"
    )

    output = ROOT / "results/challenge_retest.csv"

    pd.DataFrame(records).to_csv(
        output, index=False
    )

    print("\nSaved to:", output)


if __name__ == "__main__":
    main()
