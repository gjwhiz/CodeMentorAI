
import json
import urllib.request

from pathlib import Path
from normalize import normalize_code

ROOT = Path(__file__).resolve().parent.parent

API = "http://localhost:2000/api/v2/execute"

PROBLEMS = {}


def add_problem(
    problem_id,
    name,
    description,
    solutions,
    tests
):

    PROBLEMS[name] = {
        "problem_id": problem_id,
        "description": description,
        "solutions": [
            {
                "reference_id": f"R{i:02d}",
                "source_code": code,
                "normalized_code": normalize_code(code)
            }
            for i, code in enumerate(solutions, 1)
        ],
        "tests": [
            {
                "input": str(stdin),
                "expected": str(expected)
            }
            for stdin, expected in tests
        ]
    }


add_problem(
    "V001",
    "simple_interest",
    "Read principal, annual rate and time as "
    "nonnegative integers on one line. Print "
    "simple interest with two decimal places.",
    [
        """p,r,t=map(int,input().split())
interest=p*r*t/100
print(f"{interest:.2f}")""",

        """p,r,t=map(int,input().split())
print(f"{p*(r/100)*t:.2f}")"""
    ],
    [
        ("1000 5 2", "100.00"),
        ("5000 10 3", "1500.00"),
        ("1000 0 5", "0.00"),
        ("2500 4 1", "100.00"),
        ("1200 7 2", "168.00"),
        ("333 5 1", "16.65"),
        ("500 8 0", "0.00")
    ]
)


add_problem(
    "V002",
    "second_largest",
    "Read space-separated integers containing at "
    "least two distinct values. Print the second "
    "largest distinct value.",
    [
        """a=list(map(int,input().split()))
a=sorted(set(a))
print(a[-2])""",

        """a=list(map(int,input().split()))
largest=max(a)
second=max(x for x in a if x!=largest)
print(second)"""
    ],
    [
        ("1 2 3 4 5", 4),
        ("10 10 8 7", 8),
        ("-5 -2 -8", -5),
        ("2 1", 1),
        ("0 0 -1", -1),
        ("9 3 9 5", 5),
        ("100 99 98", 99)
    ]
)


add_problem(
    "V003",
    "leap_year",
    "Read a positive Gregorian calendar year. "
    "Print YES if leap year, otherwise NO.",
    [
        """y=int(input())
if y%400==0 or (y%4==0 and y%100!=0):
    print("YES")
else:
    print("NO")""",

        """y=int(input())
if y%400==0:
    print("YES")
elif y%100==0:
    print("NO")
elif y%4==0:
    print("YES")
else:
    print("NO")"""
    ],
    [
        (2000, "YES"),
        (1900, "NO"),
        (2024, "YES"),
        (2023, "NO"),
        (2100, "NO"),
        (2400, "YES"),
        (2028, "YES")
    ]
)


add_problem(
    "V004",
    "fibonacci",
    "Read integer n between 0 and 50. "
    "Print Fibonacci number F(n), where "
    "F(0)=0 and F(1)=1.",
    [
        """n=int(input())
a,b=0,1
for i in range(n):
    a,b=b,a+b
print(a)""",

        """n=int(input())
a=0
b=1
i=0
while i<n:
    temp=a+b
    a=b
    b=temp
    i+=1
print(a)"""
    ],
    [
        (0, 0),
        (1, 1),
        (2, 1),
        (5, 5),
        (10, 55),
        (15, 610),
        (20, 6765)
    ]
)


add_problem(
    "V005",
    "gcd",
    "Read two nonnegative integers on one line. "
    "At least one must be positive. Print GCD.",
    [
        """a,b=map(int,input().split())
while b!=0:
    a,b=b,a%b
print(a)""",

        """a,b=map(int,input().split())
while b:
    temp=a%b
    a=b
    b=temp
print(a)"""
    ],
    [
        ("12 18", 6),
        ("15 25", 5),
        ("7 13", 1),
        ("20 20", 20),
        ("0 9", 9),
        ("100 80", 20),
        ("9 0", 9)
    ]
)


add_problem(
    "V006",
    "character_frequency",
    "Read a string on the first line and "
    "one character on the second line. "
    "Print its case-sensitive frequency.",
    [
        """s=input()
target=input()
count=0
for ch in s:
    if ch==target:
        count+=1
print(count)""",

        """s=input()
target=input()
print(s.count(target))"""
    ],
    [
        ("banana\na", 3),
        ("hello\nl", 2),
        ("python\nz", 0),
        ("aaaa\na", 4),
        ("Apple\na", 0),
        ("abcabc\nb", 2),
        ("\nx", 0)
    ]
)


add_problem(
    "V007",
    "prime_number",
    "Read an integer n. Print YES if n "
    "is prime, otherwise NO.",
    [
        """n=int(input())
prime=n>=2
for i in range(2,n):
    if n%i==0:
        prime=False
        break
print("YES" if prime else "NO")""",

        """n=int(input())
prime=n>=2
i=2
while i*i<=n:
    if n%i==0:
        prime=False
        break
    i+=1
print("YES" if prime else "NO")"""
    ],
    [
        (2, "YES"),
        (1, "NO"),
        (9, "NO"),
        (17, "YES"),
        (25, "NO"),
        (0, "NO"),
        (49, "NO")
    ]
)


add_problem(
    "V008",
    "list_average",
    "Read a nonempty list of space-separated "
    "integers. Print the arithmetic average "
    "with two decimal places.",
    [
        """a=list(map(int,input().split()))
total=0
for x in a:
    total+=x
print(f"{total/len(a):.2f}")""",

        """a=list(map(int,input().split()))
print(f"{sum(a)/len(a):.2f}")"""
    ],
    [
        ("1 2 3 4 5", "3.00"),
        ("10 20", "15.00"),
        ("7", "7.00"),
        ("-2 2", "0.00"),
        ("2 3", "2.50"),
        ("-5 -10", "-7.50"),
        ("1 2 2", "1.67")
    ]
)


add_problem(
    "V009",
    "palindrome",
    "Read a string. Print YES if the string "
    "is a case-sensitive palindrome, "
    "otherwise NO.",
    [
        """s=input()
print("YES" if s==s[::-1] else "NO")""",

        """s=input()
valid=True
for i in range(len(s)//2):
    if s[i]!=s[len(s)-1-i]:
        valid=False
        break
print("YES" if valid else "NO")"""
    ],
    [
        ("madam", "YES"),
        ("hello", "NO"),
        ("racecar", "YES"),
        ("a", "YES"),
        ("abba", "YES"),
        ("abca", "NO"),
        ("Madam", "NO")
    ]
)


add_problem(
    "V010",
    "integer_power",
    "Read integer base and nonnegative exponent "
    "on one line. Calculate power using a loop. "
    "Exponent is at most 20. Print the result.",
    [
        """a,b=map(int,input().split())
result=1
for i in range(b):
    result*=a
print(result)""",

        """a,b=map(int,input().split())
result=1
while b>0:
    result=result*a
    b-=1
print(result)"""
    ],
    [
        ("2 3", 8),
        ("5 0", 1),
        ("3 1", 3),
        ("2 10", 1024),
        ("-2 3", -8),
        ("-2 4", 16),
        ("0 5", 0)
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

        return json.loads(response.read())["run"]


def main():

    training = json.loads(
        (ROOT / "data/raw/multi_references.json")
        .read_text()
    )

    overlap = set(training) & set(PROBLEMS)

    assert not overlap, f"Problem overlap: {overlap}"

    accepted = 0
    rejected = 0
    executions = 0
    passed_tests = 0

    print("=" * 60)
    print("INDEPENDENT VALIDATION REFERENCES")
    print("Training problem overlap:", len(overlap))

    for family, details in PROBLEMS.items():

        print("\nProblem:", family)

        for solution in details["solutions"]:

            passed = 0

            for test in details["tests"]:

                run = execute(
                    solution["source_code"],
                    test["input"]
                )

                executions += 1

                success = (
                    run["code"] == 0
                    and run["signal"] is None
                    and run["status"] is None
                    and run["stdout"].strip()
                    == test["expected"]
                )

                if success:
                    passed += 1
                    passed_tests += 1

                else:
                    print("FAILED INPUT:", repr(
                        test["input"]
                    ))
                    print("Expected:", test["expected"])
                    print("Actual:", run["stdout"])
                    print("Error:", run["stderr"])

            total = len(details["tests"])

            print(
                solution["reference_id"],
                f"{passed}/{total}"
            )

            if passed == total:
                accepted += 1
            else:
                rejected += 1

    print("\n" + "=" * 60)
    print("VALIDATION REFERENCE SUMMARY")
    print("New programming problems:", len(PROBLEMS))
    print("Accepted references:", accepted)
    print("Rejected references:", rejected)
    print("Test executions:", executions)
    print("Passed test executions:", passed_tests)
    print("Training problem overlap:", len(overlap))

    if rejected:
        raise RuntimeError(
            "Reference validation failed. "
            "Dataset not saved."
        )

    output = ROOT / "validation/references/problems.json"

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output.write_text(
        json.dumps(PROBLEMS, indent=2)
    )

    print("\nSaved to:", output)


if __name__ == "__main__":
    main()
