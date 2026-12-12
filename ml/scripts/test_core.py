
import json

from codementor_core import analyze_submission


TESTS = [
    {
        "input": "1 2 3",
        "expected": "6",
        "visibility": "public"
    },
    {
        "input": "10 20",
        "expected": "30",
        "visibility": "hidden"
    },
    {
        "input": "-5 5",
        "expected": "0",
        "visibility": "hidden"
    }
]


PYTHON_CORRECT = """a=list(map(int,input().split()))
s=0
for x in a:
    s+=x
print(s)"""


PYTHON_WRONG = """a=list(map(int,input().split()))
s=5
for x in a:
    s+=x
print(s)"""


C_CORRECT = """#include <stdio.h>
int main() {
    int x, total = 0;
    while (scanf("%d", &x) == 1) {
        total += x;
    }
    printf("%d", total);
    return 0;
}"""


C_WRONG = """#include <stdio.h>
int main() {
    int x, total = 5;
    while (scanf("%d", &x) == 1) {
        total += x;
    }
    printf("%d", total);
    return 0;
}"""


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
print("CODEMENTOR AI END-TO-END TEST")


result = analyze_submission(
    "list_sum",
    PYTHON_CORRECT,
    TESTS
)

check(
    "Python correct submission",
    result["status"] == "passed"
    and result["score"] == 100
    and not result["ml_used"]
)


result = analyze_submission(
    "list_sum",
    PYTHON_WRONG,
    TESTS,
    hint_level=3
)

print("\nCOMPLETE INTEGRATED RESPONSE")
print(json.dumps(result, indent=2))

check(
    "Python wrong answer detected",
    result["status"] == "wrong_answer"
)

check(
    "ML classification executed",
    result["ml_used"]
)

check(
    "Initialization error detected",
    result["diagnostic_category"]
    == "initialization"
)

check(
    "Progressive hint delivered",
    result["hint"]["hint_level"] == 3
)

check(
    "Advisory diagnosis",
    result["hint"]["advisory"]
)

check(
    "Public evidence available",
    result["hint"]["evidence"]["actual"] == "11"
)

check(
    "Hidden test data protected",
    all(
        "input" not in test
        and "expected" not in test
        and "actual" not in test
        and "stderr" not in test
        for test in result["test_results"]
        if test["visibility"] == "hidden"
    )
)


result = analyze_submission(
    "list_sum",
    "if True\n    print(1)",
    TESTS[:1]
)

check(
    "Python syntax error",
    result["diagnostic_category"] == "syntax_error"
    and not result["ml_used"]
)


result = analyze_submission(
    "list_sum",
    "print(10/0)",
    TESTS[:1]
)

check(
    "Python runtime error",
    result["diagnostic_category"] == "runtime_error"
)


result = analyze_submission(
    "list_sum",
    "while True:\n    pass",
    TESTS[:1]
)

check(
    "Python timeout",
    result["diagnostic_category"] == "timeout"
)


result = analyze_submission(
    "list_sum",
    C_CORRECT,
    TESTS,
    language="c"
)

check(
    "C correct submission",
    result["status"] == "passed"
    and result["score"] == 100
)


result = analyze_submission(
    "list_sum",
    C_WRONG,
    TESTS,
    language="c"
)

check(
    "C wrong answer fallback",
    result["status"] == "wrong_answer"
    and result["diagnostic_category"] == "unknown"
    and not result["ml_used"]
)


result = analyze_submission(
    "list_sum",
    "int main() { invalid code }",
    TESTS[:1],
    language="c"
)

check(
    "C compilation error",
    result["diagnostic_category"] == "syntax_error"
)


result = analyze_submission(
    "unregistered_assignment",
    PYTHON_WRONG,
    TESTS
)

check(
    "Missing reference fallback",
    result["diagnostic_category"] == "unknown"
    and not result["ml_used"]
)


result = analyze_submission(
    "list_sum",
    PYTHON_WRONG,
    [TESTS[1]],
    hint_level=3
)

check(
    "Hidden hint evidence protected",
    result["hint"]["evidence"] is None
)


try:

    analyze_submission(
        "list_sum",
        "",
        TESTS
    )

    check("Empty submission rejected", False)

except ValueError:

    check("Empty submission rejected", True)


try:

    analyze_submission(
        "list_sum",
        PYTHON_CORRECT,
        []
    )

    check("Empty test collection rejected", False)

except ValueError:

    check("Empty test collection rejected", True)


print("\n" + "=" * 60)
print("FINAL INTEGRATION TEST RESULTS")
print("Total checks:", total)
print("Passed:", passed)
print("Failed:", total - passed)
print("Success rate:", round(passed/total*100, 2), "%")
