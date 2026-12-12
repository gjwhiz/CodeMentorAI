
import json
import ast
import urllib.request

from pathlib import Path
from collections import Counter

from mutation_engine import generate_mutations
from normalize import normalize_code

ROOT = Path(__file__).resolve().parent.parent
API = "http://localhost:2000/api/v2/execute"

references = json.loads(
    (ROOT / "data/raw/multi_references.json").read_text()
)

original = json.loads(
    (ROOT / "data/raw/reference_dataset.json").read_text()
)

OUTPUT = ROOT / "data/raw/diverse_dataset.json"


def execute(code, stdin):

    payload = {
        "language": "python",
        "version": "3.12.0",
        "files": [{
            "name": "main.py",
            "content": code
        }],
        "stdin": stdin + "\n",
        "run_timeout": 1000,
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


def evaluate(code, tests):

    results = []

    for test in tests:

        run = execute(code, test["input"])

        executed = (
            run["code"] == 0
            and run["signal"] is None
            and run["status"] is None
        )

        if not executed:
            return None

        actual = run["stdout"].strip()
        expected = test["expected"].strip()

        results.append({
            "input": test["input"],
            "expected": expected,
            "actual": actual,
            "executed": executed,
            "passed": actual == expected,
            "stderr": run["stderr"]
        })

    return results


def canonical(code):

    return ast.dump(
        ast.parse(normalize_code(code))
    )


dataset = list(original)

seen = {
    (
        row["problem_family"],
        canonical(row["source_code"])
    )
    for row in dataset
}

rejections = Counter()
generated = 0
accepted = 0

for family, details in references.items():

    template = next(
        row for row in original
        if row["problem_family"] == family
    )

    tests = template["test_results"]

    family_accepted = 0

    print("\nProcessing:", family, flush=True)

    for reference in details["solutions"]:

        code = reference["source_code"]

        mutations = generate_mutations(code)

        for mutation in mutations:

            generated += 1

            student = mutation["source_code"]
            label = mutation["error_type"]

            key = (family, canonical(student))

            if key in seen:

                rejections["duplicate"] += 1
                continue

            results = evaluate(student, tests)

            if results is None:

                rejections["execution_error"] += 1
                continue

            passed = sum(
                result["passed"]
                for result in results
            )

            total = len(results)

            if passed == total:

                rejections["all_tests_passed"] += 1
                continue

            seen.add(key)

            dataset.append({
                "sample_id": f"S{len(dataset)+1:05d}",
                "problem_id": template["problem_id"],
                "problem_family": family,
                "description": details["description"],
                "language": "python",
                "source_code": student,
                "reference_code": code,
                "origin_reference_id":
                    reference["reference_id"],
                "error_type": label,
                "passed_tests": passed,
                "failed_tests": total - passed,
                "score": round(
                    passed / total * 100, 2
                ),
                "test_results": results,
                "generation_method": "ast_mutation"
            })

            accepted += 1
            family_accepted += 1

    print(
        "New accepted samples:",
        family_accepted,
        flush=True
    )

    print(
        "Total dataset size:",
        len(dataset),
        flush=True
    )

    temporary = OUTPUT.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(dataset, indent=2)
    )

    temporary.replace(OUTPUT)


print("\n" + "=" * 60)
print("DIVERSE DATASET GENERATION COMPLETED")

print("Original samples:", len(original))
print("Generated candidates:", generated)
print("New accepted samples:", accepted)
print("Total dataset samples:", len(dataset))

print("\nREJECTION SUMMARY")

for reason, count in rejections.items():
    print(reason, ":", count)

print("\nCLASS DISTRIBUTION")

for label, count in Counter(
    row["error_type"] for row in dataset
).most_common():

    print(label, ":", count)

print("\nSaved to:", OUTPUT)
