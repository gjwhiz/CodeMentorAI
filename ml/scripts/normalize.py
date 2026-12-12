
import ast
import builtins

BUILTINS = set(dir(builtins))


class VariableNormalizer(ast.NodeTransformer):

    def __init__(self):
        self.names = {}

    def rename(self, name):

        if name in BUILTINS:
            return name

        if name not in self.names:
            self.names[name] = f"v{len(self.names)}"

        return self.names[name]

    def visit_Name(self, node):
        node.id = self.rename(node.id)
        return node

    def visit_arg(self, node):
        node.arg = self.rename(node.arg)
        return node

    def visit_FunctionDef(self, node):
        node.name = self.rename(node.name)
        self.generic_visit(node)
        return node


def normalize_code(code):

    tree = ast.parse(code)

    normalizer = VariableNormalizer()

    tree = normalizer.visit(tree)

    ast.fix_missing_locations(tree)

    return ast.unparse(tree)


if __name__ == "__main__":

    reference = """
n = int(input())
print(n * n)
"""

    student = """
number = int(input())
print(number + number)
"""

    print("NORMALISATION TEST")

    print("\nOriginal reference:")
    print(reference)

    print("Normalised reference:")
    print(normalize_code(reference))

    print("\nOriginal student:")
    print(student)

    print("Normalised student:")
    print(normalize_code(student))

    print("\nTEST 2: Equivalent variable names")

    first = normalize_code(
        "x = int(input())\nprint(x * x)"
    )

    second = normalize_code(
        "value = int(input())\nprint(value * value)"
    )

    print("Equivalent:", first == second)

    print("\nTEST 3: Different operators")

    first = normalize_code(
        "x = int(input())\nprint(x * x)"
    )

    second = normalize_code(
        "value = int(input())\nprint(value + value)"
    )

    print("Different:", first != second)
