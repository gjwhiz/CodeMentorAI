import urllib.request
import json

API = "http://localhost:2000/api/v2/execute"

VERSIONS = {
    "python": "3.12.0",
    "c": "10.2.0"
}


def execute(language, code, stdin=""):
    data = {
        "language": language,
        "version": VERSIONS[language],
        "files": [{
            "name": "main.py" if language == "python" else "main.c",
            "content": code
        }],
        "stdin": stdin,
        "compile_timeout": 10000,
        "run_timeout": 2000
    }

    request = urllib.request.Request(
        API,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def evaluate(language, code, test_cases):
    passed = 0
    results = []

    for i, test in enumerate(test_cases, 1):
        result = execute(language, code, test["input"])

        compile_result = result.get("compile")
        run = result.get("run", {})

        actual = run.get("stdout", "").strip()
        expected = test["expected"].strip()

        if compile_result and compile_result.get("code") != 0:
            status = "Compilation Error"

        elif run.get("status") == "TO":
            status = "Time Limit Exceeded"

        elif run.get("code") != 0 or run.get("signal"):
            status = "Runtime Error"

        elif actual == expected:
            status = "Passed"
            passed += 1

        else:
            status = "Wrong Answer"

        results.append({
            "test_case": i,
            "input": test["input"].strip(),
            "expected": expected,
            "actual": actual,
            "status": status
        })

    return {
        "language": language,
        "total_tests": len(test_cases),
        "passed": passed,
        "failed": len(test_cases) - passed,
        "score": round(passed / len(test_cases) * 100, 2),
        "results": results
    }


test_cases = [
    {"input": "2\n", "expected": "4"},
    {"input": "5\n", "expected": "25"},
    {"input": "0\n", "expected": "0"},
    {"input": "-3\n", "expected": "9"},
    {"input": "10\n", "expected": "100"}
]

correct_python = """
n = int(input())
print(n * n)
"""

incorrect_python = """
n = int(input())
print(n + n)
"""

correct_c = """
#include <stdio.h>

int main() {
    int n;
    scanf("%d", &n);
    printf("%d", n * n);
    return 0;
}
"""

incorrect_c = """
#include <stdio.h>

int main() {
    int n;
    scanf("%d", &n);
    printf("%d", n + n);
    return 0;
}
"""

tests = [
    ("Correct Python", "python", correct_python),
    ("Incorrect Python", "python", incorrect_python),
    ("Correct C", "c", correct_c),
    ("Incorrect C", "c", incorrect_c)
]

for name, language, code in tests:
    print("\n" + "=" * 50)
    print(name)
    result = evaluate(language, code, test_cases)
    print(json.dumps(result, indent=2))
