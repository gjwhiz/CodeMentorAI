
import json
import urllib.request
from pathlib import Path

from normalize import normalize_code

ROOT = Path(__file__).resolve().parent.parent
API = "http://localhost:2000/api/v2/execute"

references = json.loads(
    (ROOT / "data/raw/references.json").read_text()
)

dataset = json.loads(
    (ROOT / "data/raw/reference_dataset.json").read_text()
)

ALTERNATIVES = {

    "square": [
        "n=int(input())\nprint(n**2)",
        "n=int(input())\nr=n*n\nprint(r)"
    ],

    "summation": [
        """n=int(input())
s=0
i=1
while i<=n:
    s+=i
    i+=1
print(s)""",

        "n=int(input())\nprint(n*(n+1)//2)",

        "n=int(input())\nprint(sum(range(1,n+1)))"
    ],

    "factorial": [
        """n=int(input())
f=1
while n>0:
    f*=n
    n-=1
print(f)""",

        """def factorial(n):
    if n==0:
        return 1
    return n*factorial(n-1)

print(factorial(int(input())))"""
    ],

    "eligibility": [
        """n=int(input())
result='FAIL'
if n>=40:
    result='PASS'
print(result)""",

        "n=int(input())\nprint('PASS' if n>=40 else 'FAIL')"
    ],

    "counting": [
        "n=int(input())\nprint(n//2)",

        """n=int(input())
c=0
i=2
while i<=n:
    c+=1
    i+=2
print(c)"""
    ],

    "rectangle_area": [
        """def area(a,b):
    return a*b

x,y=map(int,input().split())
print(area(x,y))""",

        "a,b=map(int,input().split())\nr=a*b\nprint(r)"
    ],

    "maximum_number": [
        "a,b=map(int,input().split())\nprint(max(a,b))",

        "a,b=map(int,input().split())\nprint(a if a>b else b)"
    ],

    "temperature": [
        "c=int(input())\nprint(c*1.8+32)"
    ],

    "digit_sum": [
        "n=input()\nprint(sum(int(x) for x in n))",

        """n=input()
s=0
for x in n:
    s+=int(x)
print(s)"""
    ],

    "digit_count": [
        "n=input()\nprint(len(n))",

        """n=input()
c=0
for x in n:
    c+=1
print(c)"""
    ],

    "reverse_number": [
        "n=int(input())\nprint(int(str(n)[::-1]))"
    ],

    "list_sum": [
        "a=list(map(int,input().split()))\nprint(sum(a))",

        """a=list(map(int,input().split()))
s=0
for x in a:
    s+=x
print(s)""",

        """a=list(map(int,input().split()))
s=0
i=0
while i<len(a):
    s+=a[i]
    i+=1
print(s)"""
    ],

    "positive_count": [
        """a=list(map(int,input().split()))
c=0
for i in range(len(a)):
    if a[i]>0:
        c+=1
print(c)""",

        "a=list(map(int,input().split()))\nprint(sum(1 for x in a if x>0))"
    ],

    "list_maximum": [
        "a=list(map(int,input().split()))\nprint(max(a))",

        """a=list(map(int,input().split()))
m=a[0]
for x in a:
    if x>m:
        m=x
print(m)"""
    ],

    "vowel_count": [
        """s=input()
c=0
for x in s:
    if x in 'aeiou':
        c+=1
print(c)""",

        "s=input()\nprint(sum(1 for x in s if x in 'aeiou'))"
    ],

    "reverse_string": [
        "s=input()\nprint(s[::-1])",

        """s=input()
r=''
for x in s:
    r=x+r
print(r)"""
    ],

    "cube_function": [
        """def cube(n):
    return n**3

print(cube(int(input())))"""
    ],

    "sum_of_squares": [
        "n=int(input())\nprint(n*(n+1)*(2*n+1)//6)",

        "n=int(input())\nprint(sum(i*i for i in range(1,n+1)))"
    ],

    "divisor_count": [
        "n=int(input())\nprint(sum(1 for i in range(1,n+1) if n%i==0))",

        """n=int(input())
c=0
i=1
while i<=n:
    if n%i==0:
        c+=1
    i+=1
print(c)"""
    ]
}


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


def validate(code, tests):

    for test in tests:

        run = execute(code, test["input"])

        if run["code"] != 0:
            return False

        if run["signal"] is not None:
            return False

        if run["status"] is not None:
            return False

        if run["stdout"].strip() != test["expected"].strip():
            return False

    return True


collection = {}

accepted = 0
rejected = 0
duplicates = 0

for family, reference in references.items():

    print("\nProblem:", family)

    original = next(
        sample for sample in dataset
        if sample["problem_family"] == family
    )

    candidates = [
        reference["reference_code"]
    ] + ALTERNATIVES.get(family, [])

    solutions = []
    seen = set()

    for code in candidates:

        normalized = normalize_code(code)

        if normalized in seen:
            duplicates += 1
            print("Skipped: Duplicate implementation")
            continue

        if not validate(code, original["test_results"]):
            rejected += 1
            print("Rejected: Failed test cases")
            continue

        seen.add(normalized)

        solutions.append({
            "reference_id": f"R{len(solutions)+1:02d}",
            "source_code": code,
            "normalized_code": normalized
        })

        accepted += 1
        print("Accepted reference:", len(solutions))

    if not solutions:
        raise RuntimeError(
            "No valid reference for " + family
        )

    collection[family] = {
        "description": reference["description"],
        "solutions": solutions
    }


output = ROOT / "data/raw/multi_references.json"

output.write_text(
    json.dumps(collection, indent=2)
)

print("\n" + "=" * 60)
print("MULTIPLE REFERENCE GENERATION COMPLETED")
print("Problem families:", len(collection))
print("Accepted references:", accepted)
print("Rejected references:", rejected)
print("Duplicate references:", duplicates)

print(
    "Average references per problem:",
    round(accepted / len(collection), 2)
)

print("\nREFERENCE DISTRIBUTION")

for family, details in collection.items():
    print(family, ":", len(details["solutions"]))

print("\nSaved to:", output)
