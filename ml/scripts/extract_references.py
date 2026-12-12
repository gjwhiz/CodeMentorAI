
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

references = {}

pilot_file = ROOT / "scripts/generate_dataset.py"

tree = ast.parse(pilot_file.read_text())

for node in tree.body:

    if isinstance(node, ast.Assign):

        for target in node.targets:

            if (
                isinstance(target, ast.Name)
                and target.id == "PROBLEMS"
            ):

                problems = ast.literal_eval(node.value)

                for problem in problems:

                    references[problem["family"]] = {
                        "description": problem["description"],
                        "reference_code": problem["correct"]
                    }


expanded_file = ROOT / "scripts/expand_dataset.py"

tree = ast.parse(expanded_file.read_text())

for node in tree.body:

    if not isinstance(node, ast.Expr):
        continue

    call = node.value

    if not isinstance(call, ast.Call):
        continue

    if not isinstance(call.func, ast.Name):
        continue

    if call.func.id != "add_problem":
        continue

    family = ast.literal_eval(call.args[0])
    description = ast.literal_eval(call.args[1])
    code = ast.literal_eval(call.args[2])

    references[family] = {
        "description": description,
        "reference_code": code
    }


dataset = json.loads(
    (ROOT / "data/raw/expanded_dataset.json").read_text()
)

missing = []

for sample in dataset:

    family = sample["problem_family"]

    if family not in references:
        missing.append(family)
        continue

    sample["reference_code"] = references[
        family
    ]["reference_code"]


if missing:
    raise RuntimeError(
        "Missing references: " + str(set(missing))
    )


output = ROOT / "data/raw/reference_dataset.json"

output.write_text(
    json.dumps(dataset, indent=2)
)

reference_output = ROOT / "data/raw/references.json"

reference_output.write_text(
    json.dumps(references, indent=2)
)

print("=" * 50)
print("REFERENCE EXTRACTION COMPLETED")
print("Reference solutions:", len(references))
print("Dataset samples:", len(dataset))
print("Missing references:", len(missing))

print("\nAvailable references:")

for i, family in enumerate(references, 1):
    print(f"{i}. {family}")

print("\nFirst sample:")

print("\nStudent code:")
print(dataset[0]["source_code"])

print("\nReference code:")
print(dataset[0]["reference_code"])

print("\nError label:")
print(dataset[0]["error_type"])

print("\nDataset saved:", output)
