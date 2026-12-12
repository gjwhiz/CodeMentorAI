
import json
import urllib.request
import ast

from pathlib import Path

from inference import diagnose
from hint_engine import generate_hint

ROOT = Path(__file__).resolve().parent.parent

API = "http://localhost:2000/api/v2/execute"

RUNTIMES = {
    "python": "3.12.0",
    "c": "10.2.0"
}


def execute_code(source_code, language, stdin):

    if language not in RUNTIMES:
        raise ValueError("Unsupported language")

    payload = {
        "language": language,
        "version": RUNTIMES[language],
        "files": [{
            "name": (
                "main.py"
                if language == "python"
                else "main.c"
            ),
            "content": source_code
        }],
        "stdin": stdin + "\n",
        "compile_timeout": 10000,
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

        return json.loads(response.read())


def detect_execution_error(
    response,
    language,
    source_code
):

    compile_result = response.get("compile")

    if compile_result:

        if (
            compile_result.get("code") != 0
            or compile_result.get("signal")
            or compile_result.get("status")
        ):
            if compile_result.get("status") == "TO":
                return "timeout"

            return "syntax_error"

    run = response.get("run", {})

    if run.get("status") == "TO":
        return "timeout"

    if (
        run.get("code") == 0
        and not run.get("signal")
        and not run.get("status")
    ):
        return None

    if language == "python":

        try:
            ast.parse(source_code)

        except SyntaxError:
            return "syntax_error"

    return "runtime_error"


def evaluate_submission(
    source_code,
    language,
    tests
):

    results = []

    for index, test in enumerate(tests, 1):

        response = execute_code(
            source_code,
            language,
            str(test["input"])
        )

        error = detect_execution_error(
            response,
            language,
            source_code
        )

        run = response.get("run", {})
        compilation = response.get("compile") or {}

        actual = run.get("stdout", "").strip()

        expected = str(
            test["expected"]
        ).strip()

        stderr = (
            compilation.get("stderr")
            or run.get("stderr", "")
        )

        results.append({
            "test_id": index,
            "input": str(test["input"]),
            "expected": expected,
            "actual": actual,
            "executed": error is None,
            "passed": (
                error is None
                and actual == expected
            ),
            "stderr": stderr,
            "error_category": error,
            "visibility": test.get(
                "visibility", "hidden"
            )
        })

    return results


def public_test_results(results):

    safe = []

    for test in results:

        record = {
            "test_id": test["test_id"],
            "passed": test["passed"],
            "executed": test["executed"],
            "visibility": test["visibility"]
        }

        if test["visibility"] == "public":

            record.update({
                "input": test["input"][:200],
                "expected": test["expected"][:200],
                "actual": test["actual"][:200],
                "stderr": test["stderr"][:400]
            })

        safe.append(record)

    return safe


def analyze_submission(
    problem_family,
    source_code,
    tests,
    language="python",
    hint_level=1,
    references=None
):

    language = language.lower()

    if language not in RUNTIMES:
        raise ValueError("Unsupported language")

    if not source_code.strip():
        raise ValueError("Source code is empty")

    if len(source_code) > 20000:
        raise ValueError("Source code is too large")

    if not tests:
        raise ValueError("No test cases available")

    if len(tests) > 20:
        raise ValueError("Too many test cases")

    if type(hint_level) != int or hint_level not in (1, 2, 3):
        raise ValueError("Invalid hint level")

    results = evaluate_submission(
        source_code,
        language,
        tests
    )

    total = len(results)

    passed = sum(
        test["passed"] for test in results
    )

    score = round(passed / total * 100, 2)

    failures = [
        test for test in results
        if not test["executed"]
    ]

    ml_used = False

    if failures:

        status = "execution_error"

        category = failures[0]["error_category"]

    elif passed == total:

        status = "passed"
        category = "correct"

    else:

        status = "wrong_answer"

        diagnosis = diagnose(
            problem_family,
            source_code,
            results,
            language=language,
            references=references
        )

        category = diagnosis["category"]

        ml_used = diagnosis["ml_used"]

    hint = generate_hint(
        category,
        results,
        hint_level
    )

    return {
        "problem_family": problem_family,
        "language": language,
        "status": status,
        "score": score,
        "passed_tests": passed,
        "failed_tests": total - passed,
        "total_tests": total,
        "ml_used": ml_used,
        "diagnostic_category": category,
        "test_results": public_test_results(results),
        "hint": hint
    }
