
import ast
import json

from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher

from normalize import normalize_code

ROOT = Path(__file__).resolve().parent.parent

REFERENCES = json.loads(
    (ROOT / "data/raw/multi_references.json").read_text()
)


def similarity(first, second):

    return SequenceMatcher(
        None,
        first,
        second,
        autojunk=False
    ).ratio()


def node_sequence(tree):

    return [
        type(node).__name__
        for node in ast.walk(tree)
    ]


def distribution_similarity(first, second):

    first = Counter(first)
    second = Counter(second)

    intersection = sum(
        (first & second).values()
    )

    union = sum(
        (first | second).values()
    )

    return intersection / union if union else 1.0


def calculate_similarity(student_code, reference_code):

    student = ast.parse(
        normalize_code(student_code)
    )

    reference = ast.parse(
        normalize_code(reference_code)
    )

    student_nodes = node_sequence(student)
    reference_nodes = node_sequence(reference)

    structural = similarity(
        student_nodes,
        reference_nodes
    )

    representation = similarity(
        ast.dump(student),
        ast.dump(reference)
    )

    distribution = distribution_similarity(
        student_nodes,
        reference_nodes
    )

    score = (
        0.50 * structural
        + 0.30 * representation
        + 0.20 * distribution
    )

    return {
        "score": score,
        "structural": structural,
        "representation": representation,
        "distribution": distribution
    }


def select_reference(family, student_code):

    if family not in REFERENCES:

        raise ValueError(
            "Unknown problem: " + family
        )

    candidates = []

    for reference in REFERENCES[family]["solutions"]:

        scores = calculate_similarity(
            student_code,
            reference["source_code"]
        )

        candidates.append({
            "reference_id": reference["reference_id"],
            "source_code": reference["source_code"],
            **scores
        })

    candidates.sort(
        key=lambda row: row["score"],
        reverse=True
    )

    return candidates[0], candidates


TESTS = [

    (
        "summation",
        "While loop with off-by-one error",
        """limit = int(input())
total = 0
i = 1
while i < limit:
    total += i
    i += 1
print(total)""",
        "R02"
    ),

    (
        "summation",
        "For loop with off-by-one error",
        """number = int(input())
total = 0
for x in range(1, number):
    total += x
print(total)""",
        "R01"
    ),

    (
        "summation",
        "Incorrect mathematical formula",
        """number = int(input())
print(number * (number - 1) // 2)""",
        "R03"
    ),

    (
        "square",
        "Incorrect exponent",
        """number = int(input())
print(number ** 3)""",
        "R02"
    ),

    (
        "factorial",
        "Wrong while loop initialisation",
        """number = int(input())
product = 0
while number > 0:
    product *= number
    number -= 1
print(product)""",
        "R02"
    ),

    (
        "list_sum",
        "Incorrect accumulator",
        """values = list(map(int,input().split()))
total = 5
for value in values:
    total += value
print(total)""",
        "R03"
    ),

    (
        "maximum_number",
        "Incorrect ternary condition",
        """x,y=map(int,input().split())
print(x if x<y else y)""",
        "R03"
    ),

    (
        "vowel_count",
        "Incorrect counter update",
        """text=input()
count=0
for character in text:
    if character in 'aeiou':
        count+=2
print(count)""",
        "R02"
    )
]


def main():

    passed = 0

    print("=" * 60)
    print("AUTOMATIC REFERENCE SELECTION TEST")

    for family, description, code, expected in TESTS:

        best, candidates = select_reference(
            family,
            code
        )

        print("\n" + "=" * 60)
        print("Problem:", family)
        print("Scenario:", description)

        print("\nStudent code:")
        print(code)

        print("\nCandidate scores:")

        for candidate in candidates:

            print(
                candidate["reference_id"],
                f'{candidate["score"] * 100:.2f}%'
            )

        print("\nExpected reference:", expected)
        print("Selected reference:", best["reference_id"])

        print("\nSelected source code:")
        print(best["source_code"])

        success = best["reference_id"] == expected

        if success:
            passed += 1

        print(
            "\nResult:",
            "PASS" if success else "FAIL"
        )

    print("\n" + "=" * 60)
    print("REFERENCE SELECTION RESULTS")
    print("Passed:", passed, "/", len(TESTS))

    print(
        "Selection accuracy:",
        round(passed / len(TESTS) * 100, 2),
        "%"
    )


if __name__ == "__main__":
    main()

