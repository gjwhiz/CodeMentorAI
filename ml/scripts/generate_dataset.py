
import json
import urllib.request
from pathlib import Path
from collections import Counter

API = "http://localhost:2000/api/v2/execute"

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "data" / "raw" / "pilot_dataset.json"

PROBLEMS = [
    {
        "id": "P001",
        "family": "square",
        "description": "Calculate the square of an integer.",
        "correct": "n=int(input())\nprint(n*n)",
        "tests": [
            ("2", "4"),
            ("5", "25"),
            ("0", "0"),
            ("-3", "9"),
            ("10", "100")
        ],
        "mutations": [
            ("wrong_operator",
             "n=int(input())\nprint(n+n)"),
            ("wrong_operator",
             "n=int(input())\nprint(n-n)"),
            ("wrong_output",
             "n=int(input())\nr=n*n\nprint(n)")
        ]
    },
    {
        "id": "P002",
        "family": "summation",
        "description": "Calculate the sum of integers from 1 to n.",
        "correct": "n=int(input())\ns=0\nfor i in range(1,n+1):\n s+=i\nprint(s)",
        "tests": [
            ("1", "1"),
            ("3", "6"),
            ("5", "15"),
            ("0", "0"),
            ("10", "55")
        ],
        "mutations": [
            ("off_by_one",
             "n=int(input())\ns=0\nfor i in range(1,n):\n s+=i\nprint(s)"),
            ("wrong_initialization",
             "n=int(input())\ns=1\nfor i in range(1,n+1):\n s+=i\nprint(s)"),
            ("wrong_update",
             "n=int(input())\ns=0\nfor i in range(1,n+1):\n s+=1\nprint(s)"),
            ("wrong_output",
             "n=int(input())\ns=0\nfor i in range(1,n+1):\n s+=i\nprint(n)")
        ]
    },
    {
        "id": "P003",
        "family": "factorial",
        "description": "Calculate the factorial of a non-negative integer.",
        "correct": "n=int(input())\nf=1\nfor i in range(1,n+1):\n f*=i\nprint(f)",
        "tests": [
            ("0", "1"),
            ("1", "1"),
            ("3", "6"),
            ("5", "120"),
            ("6", "720")
        ],
        "mutations": [
            ("wrong_initialization",
             "n=int(input())\nf=0\nfor i in range(1,n+1):\n f*=i\nprint(f)"),
            ("off_by_one",
             "n=int(input())\nf=1\nfor i in range(1,n):\n f*=i\nprint(f)"),
            ("wrong_operator",
             "n=int(input())\nf=1\nfor i in range(1,n+1):\n f+=i\nprint(f)")
        ]
    },
    {
        "id": "P004",
        "family": "eligibility",
        "description": "Print PASS if marks are at least 40, otherwise FAIL.",
        "correct": "n=int(input())\nif n>=40:\n print('PASS')\nelse:\n print('FAIL')",
        "tests": [
            ("39", "FAIL"),
            ("40", "PASS"),
            ("41", "PASS"),
            ("0", "FAIL"),
            ("100", "PASS")
        ],
        "mutations": [
            ("wrong_condition",
             "n=int(input())\nif n>40:\n print('PASS')\nelse:\n print('FAIL')"),
            ("wrong_condition",
             "n=int(input())\nif n<40:\n print('PASS')\nelse:\n print('FAIL')"),
            ("wrong_output",
             "n=int(input())\nif n>=40:\n print('FAIL')\nelse:\n print('PASS')")
        ]
    },
    {
        "id": "P005",
        "family": "counting",
        "description": "Count the even integers from 1 to n.",
        "correct": "n=int(input())\nc=0\nfor i in range(1,n+1):\n if i%2==0:\n  c+=1\nprint(c)",
        "tests": [
            ("0", "0"),
            ("1", "0"),
            ("2", "1"),
            ("5", "2"),
            ("10", "5")
        ],
        "mutations": [
            ("wrong_condition",
             "n=int(input())\nc=0\nfor i in range(1,n+1):\n if i%2!=0:\n  c+=1\nprint(c)"),
            ("wrong_update",
             "n=int(input())\nc=0\nfor i in range(1,n+1):\n if i%2==0:\n  c+=2\nprint(c)"),
            ("wrong_initialization",
             "n=int(input())\nc=1\nfor i in range(1,n+1):\n if i%2==0:\n  c+=1\nprint(c)"),
            ("off_by_one",
             "n=int(input())\nc=0\nfor i in range(1,n):\n if i%2==0:\n  c+=1\nprint(c)")
        ]
    }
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

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def evaluate(code, tests):
    results = []

    for stdin, expected in tests:
        response = execute(code, stdin)
        run = response["run"]

        actual = run["stdout"].strip()

        executed = (
            run["code"] == 0
            and run["signal"] is None
            and run["status"] is None
        )

        results.append({
            "input": stdin,
            "expected": expected,
            "actual": actual,
            "executed": executed,
            "passed": executed and actual == expected,
            "stderr": run["stderr"]
        })

    return results


dataset = []
rejected = 0
seen = set()

for problem in PROBLEMS:

    print("\nProcessing:", problem["description"])

    reference = evaluate(
        problem["correct"],
        problem["tests"]
    )

    if not all(r["passed"] for r in reference):
        raise RuntimeError(
            "Invalid reference solution: " + problem["id"]
        )

    for label, code in problem["mutations"]:

        key = (problem["id"], code)

        if key in seen:
            rejected += 1
            continue

        seen.add(key)

        results = evaluate(code, problem["tests"])

        passed = sum(r["passed"] for r in results)
        total = len(results)

        if not all(r["executed"] for r in results):
            print("Rejected: Execution error")
            rejected += 1
            continue

        if passed == total:
            print("Rejected: Mutation passed every test")
            rejected += 1
            continue

        sample = {
            "sample_id": f"S{len(dataset)+1:04d}",
            "problem_id": problem["id"],
            "problem_family": problem["family"],
            "description": problem["description"],
            "language": "python",
            "source_code": code,
            "error_type": label,
            "passed_tests": passed,
            "failed_tests": total - passed,
            "score": round(passed / total * 100, 2),
            "test_results": results
        }

        dataset.append(sample)

        print(
            f"Accepted: {label} | "
            f"Passed: {passed}/{total}"
        )

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with open(OUTPUT, "w") as file:
    json.dump(dataset, file, indent=2)

print("\n" + "=" * 50)
print("DATASET GENERATION COMPLETED")
print("Accepted samples:", len(dataset))
print("Rejected samples:", rejected)
print("Problem families:", len(PROBLEMS))

print("\nClass distribution:")

for label, count in Counter(
    row["error_type"] for row in dataset
).items():
    print(label, ":", count)

print("\nDataset saved:", OUTPUT)

