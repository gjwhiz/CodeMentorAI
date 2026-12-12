
import ast
import copy


ARITHMETIC = {
    ast.Add: [ast.Sub, ast.Mult],
    ast.Sub: [ast.Add],
    ast.Mult: [ast.Add, ast.Sub],
    ast.Div: [ast.Mult, ast.FloorDiv],
    ast.FloorDiv: [ast.Div, ast.Mult],
    ast.Mod: [ast.FloorDiv],
    ast.Pow: [ast.Mult]
}

COMPARISONS = {
    ast.Gt: [ast.GtE, ast.Lt],
    ast.GtE: [ast.Gt, ast.LtE],
    ast.Lt: [ast.LtE, ast.Gt],
    ast.LtE: [ast.Lt, ast.GtE],
    ast.Eq: [ast.NotEq],
    ast.NotEq: [ast.Eq],
    ast.In: [ast.NotIn],
    ast.NotIn: [ast.In]
}


def generate_mutations(code):

    tree = ast.parse(code)

    mutations = []
    seen = set()

    original = ast.dump(tree)

    def add(label, index, modify):

        cloned = copy.deepcopy(tree)
        nodes = list(ast.walk(cloned))

        modify(nodes[index])

        ast.fix_missing_locations(cloned)

        try:
            compile(cloned, "<mutation>", "exec")
            mutated = ast.unparse(cloned)
        except (SyntaxError, ValueError, TypeError):
            return

        key = ast.dump(ast.parse(mutated))

        if key == original or key in seen:
            return

        seen.add(key)

        mutations.append({
            "error_type": label,
            "source_code": mutated
        })

    for index, node in enumerate(ast.walk(tree)):

        if isinstance(node, ast.BinOp):

            for operator in ARITHMETIC.get(
                type(node.op), []
            ):

                add(
                    "wrong_operator",
                    index,
                    lambda n, op=operator:
                    setattr(n, "op", op())
                )

        if isinstance(node, ast.Compare):

            for position, current in enumerate(node.ops):

                for operator in COMPARISONS.get(
                    type(current), []
                ):

                    add(
                        "wrong_condition",
                        index,
                        lambda n, p=position, op=operator:
                        n.ops.__setitem__(p, op())
                    )

        if isinstance(node, ast.Call):

            if (
                isinstance(node.func, ast.Name)
                and node.func.id == "range"
                and len(node.args) in (1, 2)
            ):

                for operator in [ast.Add, ast.Sub]:

                    def change_boundary(n, op=operator):

                        n.args[-1] = ast.BinOp(
                            left=n.args[-1],
                            op=op(),
                            right=ast.Constant(value=1)
                        )

                    add(
                        "off_by_one",
                        index,
                        change_boundary
                    )

        if isinstance(node, ast.Assign):

            if (
                len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant)
                and type(node.value.value) == int
            ):

                for value in [0, 1, 2]:

                    if value == node.value.value:
                        continue

                    add(
                        "wrong_initialization",
                        index,
                        lambda n, v=value:
                        setattr(n, "value",
                                ast.Constant(value=v))
                    )

        if isinstance(node, ast.AugAssign):

            for value in [0, 1, 2]:

                add(
                    "wrong_update",
                    index,
                    lambda n, v=value:
                    setattr(n, "value",
                            ast.Constant(value=v))
                )

        if isinstance(node, ast.Call):

            if (
                isinstance(node.func, ast.Name)
                and node.func.id == "print"
                and len(node.args) == 1
            ):

                variables = sorted({
                    n.id for n in ast.walk(tree)
                    if isinstance(n, ast.Name)
                    and isinstance(n.ctx, ast.Store)
                })

                for variable in variables:

                    add(
                        "wrong_output",
                        index,
                        lambda n, v=variable:
                        n.args.__setitem__(
                            0,
                            ast.Name(
                                id=v,
                                ctx=ast.Load()
                            )
                        )
                    )

        if isinstance(node, ast.Return):

            if node.value is not None:

                for value in [0, 1]:

                    add(
                        "wrong_output",
                        index,
                        lambda n, v=value:
                        setattr(n, "value",
                                ast.Constant(value=v))
                    )

    return mutations


if __name__ == "__main__":

    code = """n=int(input())
s=0
for i in range(1,n+1):
    s+=i
print(s)"""

    mutations = generate_mutations(code)

    print("MUTATION ENGINE TEST")
    print("Generated candidates:", len(mutations))

    for i, mutation in enumerate(mutations, 1):

        print("\nMutation:", i)
        print("Label:", mutation["error_type"])
        print(mutation["source_code"])
