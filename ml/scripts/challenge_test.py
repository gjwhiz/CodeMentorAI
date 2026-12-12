
import json
import pandas as pd
import urllib.request

from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report

from features import extract_features
from reference_features import structural_features
from baseline import predict_rule

ROOT = Path(__file__).resolve().parent.parent
API = "http://localhost:2000/api/v2/execute"

df = pd.read_csv(
    ROOT / "data/processed/reference_features.csv"
)

dataset = json.loads(
    (ROOT / "data/raw/reference_dataset.json").read_text()
)

references = json.loads(
    (ROOT / "data/raw/references.json").read_text()
)

columns = [
    c for c in df.columns
    if c.startswith("diff_")
    or c.startswith("absdiff_")
]

columns += list(structural_features(
    dataset[0]["source_code"],
    dataset[0]["reference_code"]
).keys())

model = RandomForestClassifier(
    n_estimators=200,
    max_depth=8,
    class_weight="balanced",
    random_state=42
)

model.fit(df[columns], df["error_type"])

CHALLENGES = [

    (
        "square",
        "wrong_operator",
        """number = int(input())
answer = number ** 3
print(answer)"""
    ),

    (
        "rectangle_area",
        "wrong_operator",
        """length, width = map(int, input().split())
def area(x, y):
    return x + y
print(area(length, width))"""
    ),

    (
        "summation",
        "off_by_one",
        """limit = int(input())
total = 0
i = 1
while i < limit:
    total += i
    i += 1
print(total)"""
    ),

    (
        "list_sum",
        "off_by_one",
        """numbers = list(map(int, input().split()))
total = 0
for value in numbers[1:]:
    total += value
print(total)"""
    ),

    (
        "eligibility",
        "wrong_condition",
        """marks = int(input())
result = 'FAIL'
if marks > 40:
    result = 'PASS'
print(result)"""
    ),

    (
        "maximum_number",
        "wrong_condition",
        """x, y = map(int, input().split())
answer = x if x < y else y
print(answer)"""
    ),

    (
        "factorial",
        "wrong_initialization",
        """number = int(input())
product = 0
while number > 0:
    product *= number
    number -= 1
print(product)"""
    ),

    (
        "list_sum",
        "wrong_initialization",
        """values = list(map(int, input().split()))
total = 5
for value in values:
    total += value
print(total)"""
    ),

    (
        "positive_count",
        "wrong_update",
        """numbers = list(map(int, input().split()))
count = 0
for number in numbers:
    if number > 0:
        count = count + 3
print(count)"""
    ),

    (
        "vowel_count",
        "wrong_update",
        """text = input()
count = 0
for character in text:
    if character in 'aeiou':
        count = count + 2
print(count)"""
    ),

    (
        "reverse_number",
        "wrong_output",
        """number = int(input())
answer = int(str(number)[::-1])
print(number)"""
    ),

    (
        "cube_function",
        "wrong_output",
        """def calculate(value):
    result = value ** 3
    return value

number = int(input())
print(calculate(number))"""
    ),

    (
        "square",
        "correct",
        """value = int(input())
print(value ** 2)"""
    ),

    (
        "summation",
        "correct",
        """number = int(input())
print(number * (number + 1) // 2)"""
    ),

    (
        "list_sum",
        "correct",
        """numbers = list(map(int, input().split()))
print(sum(numbers))"""
    )
]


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
        row for row in dataset
        if row["problem_family"] == family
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
            )
        })

    return results


def build_features(code, reference, results):

    sample = {
        "source_code": code,
        "test_results": results
    }

    student = extract_features(sample)

    ref = extract_features({
        **sample,
        "source_code": reference
    })

    row = dict(student)

    for name in student:

        if "diff_" + name not in columns:
            continue

        difference = student[name] - ref[name]

        row["diff_" + name] = difference
        row["absdiff_" + name] = abs(difference)

    row.update(
        structural_features(code, reference)
    )

    return row


actual_labels = []
ml_predictions = []
rule_predictions = []

correct_total = 0
correct_accepted = 0
invalid = 0

records = []

print("=" * 60)
print("ALTERNATIVE IMPLEMENTATION CHALLENGE")


for family, expected_label, code in CHALLENGES:

    results = evaluate(family, code)

    passed = sum(r["passed"] for r in results)

    print("\nProblem:", family)
    print("Expected label:", expected_label)
    print(f"Tests passed: {passed}/{len(results)}")

    if not all(r["executed"] for r in results):
        print("INVALID: Execution error")
        invalid += 1
        continue

    if expected_label == "correct":

        correct_total += 1

        if passed == len(results):
            correct_accepted += 1
            print("CORRECT: ML classifier bypassed")
        else:
            print("INVALID: Correct sample failed")
            invalid += 1

        continue

    if passed == len(results):
        print("INVALID: Error not detected by tests")
        invalid += 1
        continue

    reference = references[family]["reference_code"]

    row = build_features(
        code, reference, results
    )

    X = pd.DataFrame([row])[columns]

    prediction = model.predict(X)[0]
    probability = model.predict_proba(X).max()

    rule = predict_rule(row)

    actual_labels.append(expected_label)
    ml_predictions.append(prediction)
    rule_predictions.append(rule)

    print("ML prediction:", prediction)
    print("ML probability score:", round(probability, 3))
    print("Rule prediction:", rule)

    print(
        "ML result:",
        "PASS" if prediction == expected_label
        else "FAIL"
    )

    print(
        "Rule result:",
        "PASS" if rule == expected_label
        else "FAIL"
    )

    records.append({
        "problem": family,
        "expected": expected_label,
        "ml_prediction": prediction,
        "rule_prediction": rule,
        "probability_score": probability,
        "passed_tests": passed
    })


print("\n" + "=" * 60)
print("FINAL CHALLENGE RESULTS")

print("Valid erroneous samples:", len(actual_labels))
print("Invalid samples:", invalid)

if actual_labels:

    print(
        "ML accuracy:",
        round(
            accuracy_score(
                actual_labels,
                ml_predictions
            ) * 100, 2
        ),
        "%"
    )

    print(
        "Rule accuracy:",
        round(
            accuracy_score(
                actual_labels,
                rule_predictions
            ) * 100, 2
        ),
        "%"
    )

    print("\nML CLASSIFICATION REPORT")

    print(classification_report(
        actual_labels,
        ml_predictions,
        zero_division=0
    ))

print(
    "Correct submissions accepted:",
    f"{correct_accepted}/{correct_total}"
)

output = ROOT / "results/challenge_results.csv"

pd.DataFrame(records).to_csv(
    output, index=False
)

print("Results saved:", output)
