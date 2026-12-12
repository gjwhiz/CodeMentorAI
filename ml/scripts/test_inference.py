
import json

from inference import diagnose
from hint_engine import generate_hint


FAILED = {
    "input": "1 2 3",
    "expected": "6",
    "actual": "11",
    "executed": True,
    "passed": False,
    "stderr": "",
    "visibility": "public"
}

CORRECT = {
    **FAILED,
    "actual": "6",
    "passed": True
}

RUNTIME = {
    **FAILED,
    "actual": "",
    "executed": False,
    "stderr": "ZeroDivisionError"
}

CODE = """a=list(map(int,input().split()))
s=5
for x in a:
    s+=x
print(s)"""

passed = 0
total = 0


def check(name, condition):

    global passed, total

    total += 1

    if condition:
        passed += 1

    print(
        name + ":",
        "PASS" if condition else "FAIL"
    )


print("=" * 60)
print("FROZEN MODEL INFERENCE TEST")

result = diagnose(
    "list_sum",
    CODE,
    [FAILED]
)

print("\nML DIAGNOSTIC RESPONSE")

print(json.dumps(result, indent=2))

check(
    "ML inference executed",
    result["ml_used"]
)

check(
    "Initialization diagnosis",
    result["category"] == "initialization"
)

check(
    "Advisory classification",
    result["advisory"]
)

check(
    "Prediction score available",
    result["prediction_score"] is not None
)

check(
    "Reference similarity available",
    result["reference_similarity"] is not None
)

print("\nINFERENCE AND HINT INTEGRATION")

for level in (1, 2, 3):

    hint = generate_hint(
        result["category"],
        [FAILED],
        level
    )

    print("\nHint level:", level)
    print(json.dumps(hint, indent=2))

    check(
        f"Hint level {level}",
        hint["category"] == "initialization"
        and hint["hint_level"] == level
    )

print("\nFALLBACK TESTS")

result = diagnose(
    "list_sum",
    CODE,
    [CORRECT]
)

check(
    "Correct submission bypass",
    result["category"] == "correct"
    and not result["ml_used"]
)

result = diagnose(
    "list_sum",
    CODE,
    [RUNTIME]
)

check(
    "Execution failure bypass",
    result["reason"] == "execution_failure"
    and not result["ml_used"]
)

result = diagnose(
    "list_sum",
    CODE,
    [FAILED],
    language="c"
)

check(
    "Unsupported language fallback",
    result["reason"] == "unsupported_language"
)

result = diagnose(
    "unavailable_problem",
    CODE,
    [FAILED]
)

check(
    "Missing reference fallback",
    result["reason"] == "missing_reference"
)

result = diagnose(
    "list_sum",
    CODE,
    []
)

check(
    "Empty test results fallback",
    result["reason"] == "no_test_results"
)

result = diagnose(
    "list_sum",
    "if True",
    [FAILED]
)

check(
    "Invalid syntax fallback",
    result["reason"] == "invalid_python_syntax"
)

result = diagnose(
    "list_sum",
    "",
    [FAILED]
)

check(
    "Empty code fallback",
    result["reason"] == "empty_source"
)

print("\n" + "=" * 60)
print("FINAL INFERENCE TEST RESULTS")
print("Total checks:", total)
print("Passed:", passed)
print("Failed:", total - passed)
print("Success rate:", round(passed/total*100, 2), "%")
