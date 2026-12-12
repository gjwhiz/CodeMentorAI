
import json
import urllib.request
import ast
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
API = "http://localhost:2000/api/v2/execute"

PILOT = ROOT / "data/raw/pilot_dataset.json"
OUTPUT = ROOT / "data/raw/expanded_dataset.json"

PROBLEMS = []


def add_problem(family, description, code, inputs,
                expected, mutations):

    PROBLEMS.append({
        "family": family,
        "description": description,
        "correct": code,
        "tests": list(zip(inputs, expected)),
        "mutations": mutations
    })


add_problem(
    "rectangle_area",
    "Calculate the area of a rectangle.",
    "a,b=map(int,input().split())\nprint(a*b)",
    ["2 3", "5 4", "0 8", "1 9", "10 10"],
    ["6", "20", "0", "9", "100"],
    [
        ("wrong_operator", "a*b", "a+b"),
        ("wrong_operator", "a*b", "a-b"),
        ("wrong_output", "print(a*b)", "print(a)")
    ]
)

add_problem(
    "maximum_number",
    "Print the larger of two integers.",
    "a,b=map(int,input().split())\nif a>b:\n print(a)\nelse:\n print(b)",
    ["2 5", "8 3", "-2 -5", "4 4", "0 1"],
    ["5", "8", "-2", "4", "1"],
    [
        ("wrong_condition", "a>b", "a<b"),
        ("wrong_output", "print(a)", "print(b)")
    ]
)

add_problem(
    "temperature",
    "Convert Celsius to Fahrenheit using integer inputs.",
    "c=int(input())\nf=c*9/5+32\nprint(f)",
    ["0", "10", "100", "-40", "20"],
    ["32.0", "50.0", "212.0", "-40.0", "68.0"],
    [
        ("wrong_operator", "+32", "-32"),
        ("wrong_operator", "*9", "+9"),
        ("wrong_output", "print(f)", "print(c)")
    ]
)

add_problem(
    "digit_sum",
    "Calculate the sum of digits of a non-negative integer.",
    "n=int(input())\ns=0\nwhile n>0:\n s+=n%10\n n//=10\nprint(s)",
    ["0", "123", "999", "105", "42"],
    ["0", "6", "27", "6", "6"],
    [
        ("wrong_initialization", "s=0", "s=1"),
        ("wrong_update", "s+=n%10", "s+=1"),
        ("wrong_condition", "n>0", "n>9"),
        ("wrong_operator", "s+=n%10", "s*=n%10")
    ]
)

add_problem(
    "digit_count",
    "Count the digits of a positive integer.",
    "n=int(input())\nc=0\nwhile n>0:\n c+=1\n n//=10\nprint(c)",
    ["1", "123", "9999", "10", "100000"],
    ["1", "3", "4", "2", "6"],
    [
        ("wrong_initialization", "c=0", "c=1"),
        ("wrong_update", "c+=1", "c+=2"),
        ("wrong_condition", "n>0", "n>9"),
        ("wrong_output", "print(c)", "print(n)")
    ]
)

add_problem(
    "reverse_number",
    "Reverse the digits of a non-negative integer.",
    "n=int(input())\nr=0\nwhile n>0:\n r=r*10+n%10\n n//=10\nprint(r)",
    ["123", "100", "9", "502", "0"],
    ["321", "1", "9", "205", "0"],
    [
        ("wrong_initialization", "r=0", "r=1"),
        ("wrong_operator", "r*10", "r+10"),
        ("wrong_condition", "n>0", "n>9"),
        ("wrong_output", "print(r)", "print(n)")
    ]
)

add_problem(
    "list_sum",
    "Calculate the sum of all integers in a list.",
    "a=list(map(int,input().split()))\ns=0\nfor i in range(len(a)):\n s+=a[i]\nprint(s)",
    ["1 2 3", "5", "-2 2", "0 0", "4 5 6"],
    ["6", "5", "0", "0", "15"],
    [
        ("wrong_initialization", "s=0", "s=1"),
        ("off_by_one", "range(len(a))", "range(len(a)-1)"),
        ("wrong_update", "s+=a[i]", "s+=1"),
        ("wrong_operator", "s+=a[i]", "s-=a[i]")
    ]
)

add_problem(
    "positive_count",
    "Count positive integers in a list.",
    "a=list(map(int,input().split()))\nc=0\nfor x in a:\n if x>0:\n  c+=1\nprint(c)",
    ["1 -2 3", "0 0", "-5 -2", "1 2 3", "0 1"],
    ["2", "0", "0", "3", "1"],
    [
        ("wrong_condition", "x>0", "x>=0"),
        ("wrong_condition", "x>0", "x<0"),
        ("wrong_initialization", "c=0", "c=1"),
        ("wrong_update", "c+=1", "c+=2")
    ]
)

add_problem(
    "list_maximum",
    "Find the maximum value in a non-empty list.",
    "a=list(map(int,input().split()))\nm=a[0]\nfor i in range(1,len(a)):\n if a[i]>m:\n  m=a[i]\nprint(m)",
    ["1 2 3", "-5 -2 -8", "9 4 1", "6", "2 8"],
    ["3", "-2", "9", "6", "8"],
    [
        ("wrong_initialization", "m=a[0]", "m=0"),
        ("wrong_condition", "a[i]>m", "a[i]<m"),
        ("off_by_one", "range(1,len(a))", "range(1,len(a)-1)"),
        ("wrong_output", "print(m)", "print(a[0])")
    ]
)

add_problem(
    "vowel_count",
    "Count lowercase English vowels in a string.",
    "s=input()\nc=0\nfor i in range(len(s)):\n if s[i] in 'aeiou':\n  c+=1\nprint(c)",
    ["hello", "aeiou", "xyz", "a", "code"],
    ["2", "5", "0", "1", "2"],
    [
        ("wrong_condition", "in 'aeiou'", "not in 'aeiou'"),
        ("wrong_initialization", "c=0", "c=1"),
        ("wrong_update", "c+=1", "c+=2"),
        ("off_by_one", "range(len(s))", "range(len(s)-1)")
    ]
)

add_problem(
    "reverse_string",
    "Reverse an input string.",
    "s=input()\nr=''\nfor i in range(len(s)):\n r=s[i]+r\nprint(r)",
    ["hello", "abc", "a", "python", "level"],
    ["olleh", "cba", "a", "nohtyp", "level"],
    [
        ("wrong_initialization", "r=''", "r='x'"),
        ("wrong_update", "r=s[i]+r", "r=r+s[i]"),
        ("off_by_one", "range(len(s))", "range(len(s)-1)"),
        ("wrong_output", "print(r)", "print(s)")
    ]
)

add_problem(
    "cube_function",
    "Use a function to calculate the cube of an integer.",
    "def cube(n):\n return n*n*n\nx=int(input())\nprint(cube(x))",
    ["0", "1", "2", "-3", "5"],
    ["0", "1", "8", "-27", "125"],
    [
        ("wrong_operator", "n*n*n", "n+n+n"),
        ("wrong_output", "return n*n*n", "return n")
    ]
)

add_problem(
    "sum_of_squares",
    "Calculate the sum of squares from 1 to n.",
    "n=int(input())\ns=0\nfor i in range(1,n+1):\n s+=i*i\nprint(s)",
    ["0", "1", "3", "5", "10"],
    ["0", "1", "14", "55", "385"],
    [
        ("wrong_initialization", "s=0", "s=1"),
        ("off_by_one", "range(1,n+1)", "range(1,n)"),
        ("wrong_update", "s+=i*i", "s+=i"),
        ("wrong_operator", "i*i", "i+i")
    ]
)

add_problem(
    "divisor_count",
    "Count positive divisors of a positive integer.",
    "n=int(input())\nc=0\nfor i in range(1,n+1):\n if n%i==0:\n  c+=1\nprint(c)",
    ["1", "6", "7", "12", "16"],
    ["1", "4", "2", "6", "5"],
    [
        ("off_by_one", "range(1,n+1)", "range(1,n)"),
        ("wrong_condition", "n%i==0", "n%i!=0"),
        ("wrong_initialization", "c=0", "c=1"),
        ("wrong_update", "c+=1", "c+=2")
    ]
)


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


with open(PILOT) as file:
    dataset = json.load(file)

initial_size = len(dataset)
rejected = 0

seen = {
    (
        row["problem_family"],
        ast.dump(ast.parse(row["source_code"]))
    )
    for row in dataset
}


for index, problem in enumerate(PROBLEMS, 6):

    problem_id = f"P{index:03d}"

    print("\nProcessing:", problem["family"])

    reference = evaluate(
        problem["correct"],
        problem["tests"]
    )

    if not all(r["passed"] for r in reference):
        raise RuntimeError(
            "Invalid reference: " + problem["family"]
        )

    for label, original, replacement in problem["mutations"]:

        if problem["correct"].count(original) != 1:
            rejected += 1
            print("Rejected: Ambiguous mutation")
            continue

        code = problem["correct"].replace(
            original, replacement, 1
        )

        try:
            structure = ast.dump(ast.parse(code))
        except SyntaxError:
            rejected += 1
            continue

        key = (problem["family"], structure)

        if key in seen:
            rejected += 1
            continue

        results = evaluate(code, problem["tests"])

        passed = sum(r["passed"] for r in results)
        total = len(results)

        if not all(r["executed"] for r in results):
            rejected += 1
            print("Rejected: Execution error")
            continue

        if passed == total:
            rejected += 1
            print("Rejected: All tests passed")
            continue

        seen.add(key)

        dataset.append({
            "sample_id": f"S{len(dataset)+1:04d}",
            "problem_id": problem_id,
            "problem_family": problem["family"],
            "description": problem["description"],
            "language": "python",
            "source_code": code,
            "error_type": label,
            "passed_tests": passed,
            "failed_tests": total - passed,
            "score": round(passed / total * 100, 2),
            "test_results": results
        })

        print(f"Accepted: {label} | {passed}/{total}")


with open(OUTPUT, "w") as file:
    json.dump(dataset, file, indent=2)

print("\n" + "=" * 50)
print("EXPANDED DATASET COMPLETED")
print("Original samples:", initial_size)
print("New samples:", len(dataset) - initial_size)
print("Total samples:", len(dataset))
print("Rejected mutations:", rejected)

print("Problem families:", len({
    row["problem_family"] for row in dataset
}))

print("\nClass distribution:")

for label, count in Counter(
    row["error_type"] for row in dataset
).items():
    print(label, ":", count)

print("\nSaved to:", OUTPUT)
