
import json

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

KNOWLEDGE_BASE = json.loads(
    (ROOT / "knowledge_base/hints.json").read_text()
)

ML_CATEGORIES = {
    "arithmetic",
    "control_flow",
    "initialization",
    "variable_update",
    "output_return"
}

EXECUTION_CATEGORIES = {
    "syntax_error",
    "runtime_error",
    "timeout"
}


def shorten(value, limit=200):

    value = str(value)

    if len(value) > limit:
        return value[:limit] + "..."

    return value


def generate_hint(
    category,
    test_results,
    level=1
):

    if type(level) != int or level not in (1, 2, 3):
        raise ValueError(
            "Hint level must be 1, 2 or 3"
        )

    total = len(test_results)

    passed = sum(
        bool(test.get("passed"))
        for test in test_results
    )

    failed_tests = [
        test for test in test_results
        if not test.get("passed")
    ]

    execution_failures = [
        test for test in test_results
        if not test.get("executed")
    ]

    response = {
        "category": category,
        "hint_level": level,
        "hint": "",
        "advisory": False,
        "passed_tests": passed,
        "failed_tests": total - passed,
        "total_tests": total,
        "evidence": None,
        "next_hint_available": level < 3
    }

    if total == 0:

        response["category"] = "unavailable"
        response["hint"] = (
            "No test results are available. "
            "Run your program before requesting a hint."
        )
        response["next_hint_available"] = False

        return response

    if passed == total and not execution_failures:

        response["category"] = "correct"
        response["hint"] = (
            "Your program passed all available "
            "test cases. Well done!"
        )
        response["next_hint_available"] = False

        return response

    if execution_failures:

        if category not in EXECUTION_CATEGORIES:
            category = "runtime_error"

    elif category not in ML_CATEGORIES:

        category = "unknown"

    if category not in KNOWLEDGE_BASE:

        category = "unknown"

    response["category"] = category

    response["advisory"] = (
        category in ML_CATEGORIES
    )

    hint = KNOWLEDGE_BASE[category][level - 1]

    if response["advisory"]:

        hint = (
            "Possible issue: " + hint
        )

    response["hint"] = hint

    if level == 3:

        failed = (
            execution_failures[0]
            if execution_failures
            else failed_tests[0]
        )

        if failed.get("visibility") == "public":

            evidence = {
                "input": shorten(
                    failed.get("input", "")
                ),
                "expected": shorten(
                    failed.get("expected", "")
                ),
                "actual": shorten(
                    failed.get("actual", "")
                )
            }

            if (
                category in EXECUTION_CATEGORIES
                and failed.get("stderr")
            ):

                evidence["error"] = shorten(
                    failed["stderr"], 400
                )

            response["evidence"] = evidence

        else:

            response["hint"] += (
                " A hidden test case failed. "
                "Try additional boundary cases "
                "using your own inputs."
            )

    return response
