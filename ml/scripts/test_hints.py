
from hint_engine import generate_hint


FAILED_TEST = {
    "input": "1 2 3",
    "expected": "6",
    "actual": "11",
    "executed": True,
    "passed": False,
    "stderr": "",
    "visibility": "public"
}

CORRECT_TEST = {
    **FAILED_TEST,
    "actual": "6",
    "passed": True
}

RUNTIME_TEST = {
    **FAILED_TEST,
    "executed": False,
    "actual": "",
    "stderr": "ZeroDivisionError: division by zero"
}

HIDDEN_TEST = {
    **FAILED_TEST,
    "visibility": "hidden"
}

categories = [
    "arithmetic",
    "control_flow",
    "initialization",
    "variable_update",
    "output_return",
    "unknown"
]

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
print("PROGRESSIVE HINT ENGINE TEST")

for category in categories:

    hints = []

    print("\nCATEGORY:", category)

    for level in (1, 2, 3):

        result = generate_hint(
            category,
            [FAILED_TEST],
            level
        )

        hints.append(result["hint"])

        print(
            f"Level {level}:",
            result["hint"]
        )

        check(
            "Category validation",
            result["category"] == category
        )

    check(
        "Distinct progressive hints",
        len(set(hints)) == 3
    )


print("\nSPECIAL CASE TESTS")

result = generate_hint(
    "initialization",
    [CORRECT_TEST],
    1
)

check(
    "Correct submission bypass",
    result["category"] == "correct"
)

result = generate_hint(
    "runtime_error",
    [RUNTIME_TEST],
    3
)

check(
    "Runtime error handling",
    result["category"] == "runtime_error"
)

check(
    "Exception evidence",
    "ZeroDivisionError"
    in result["evidence"]["error"]
)

for category in ["syntax_error", "timeout"]:

    result = generate_hint(
        category,
        [RUNTIME_TEST],
        2
    )

    check(
        category + " handling",
        result["category"] == category
    )

result = generate_hint(
    "unsupported_category",
    [FAILED_TEST],
    1
)

check(
    "Unknown category fallback",
    result["category"] == "unknown"
)

result = generate_hint(
    "initialization",
    [FAILED_TEST],
    3
)

check(
    "Public test evidence",
    result["evidence"]["actual"] == "11"
)

check(
    "ML advisory language",
    result["advisory"] is True
)

check(
    "Final hint level",
    result["next_hint_available"] is False
)

result = generate_hint(
    "initialization",
    [HIDDEN_TEST],
    3
)

check(
    "Hidden test protection",
    result["evidence"] is None
)

result = generate_hint(
    "unknown",
    [],
    1
)

check(
    "Empty test result handling",
    result["category"] == "unavailable"
)

try:

    generate_hint(
        "arithmetic",
        [FAILED_TEST],
        4
    )

    check("Invalid hint level", False)

except ValueError:

    check("Invalid hint level", True)


print("\n" + "=" * 60)
print("FINAL HINT ENGINE TEST RESULTS")
print("Total checks:", total)
print("Passed:", passed)
print("Failed:", total - passed)
print("Success rate:", round(passed/total*100, 2), "%")
