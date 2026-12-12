
def predict_rule(row):

    def changed(name):
        return (
            row.get(name + "_added", 0) > 0
            or row.get(name + "_removed", 0) > 0
        )

    arithmetic = changed("arithmetic_operators")
    comparison = changed("comparison_operators")
    constants = changed("constants")

    assignment = changed("assignment_structures")
    update = changed("augmented_assignment_structures")

    for_loop = changed("for_loop_structures")
    while_loop = changed("while_loop_structures")

    condition = changed("condition_structures")
    compare_structure = changed("comparison_structures")

    output = changed("print_arguments")
    return_value = changed("return_structures")

    if comparison or compare_structure:
        return "wrong_condition"

    if assignment and constants and not arithmetic:
        return "wrong_initialization"

    if for_loop and constants and not update:
        return "off_by_one"

    if update and not arithmetic:
        return "wrong_update"

    if arithmetic:
        return "wrong_operator"

    if output or return_value:
        return "wrong_output"

    if condition:
        return "wrong_condition"

    if update or while_loop:
        return "wrong_update"

    return "unknown"
