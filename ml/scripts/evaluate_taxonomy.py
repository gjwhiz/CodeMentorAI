
import pandas as pd
from pathlib import Path
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(__file__).resolve().parent.parent

df = pd.read_csv(
    ROOT / "results/challenge_retest.csv"
)

CATEGORY_MAP = {
    "off_by_one": "control_flow",
    "wrong_condition": "control_flow",
    "wrong_operator": "arithmetic",
    "wrong_initialization": "initialization",
    "wrong_update": "variable_update",
    "wrong_output": "output_return"
}

df["actual_group"] = df["expected"].map(
    CATEGORY_MAP
)

df["predicted_group"] = df["prediction"].map(
    CATEGORY_MAP
)

df["rule_group"] = df["rule_prediction"].map(
    CATEGORY_MAP
).fillna("unknown")

df["correct"] = (
    df["actual_group"] == df["predicted_group"]
)

print("=" * 60)
print("REVISED DIAGNOSTIC TAXONOMY")

print("\nOriginal ML accuracy:", round(
    accuracy_score(
        df["expected"],
        df["prediction"]
    ) * 100, 2
))

print("Grouped ML accuracy:", round(
    accuracy_score(
        df["actual_group"],
        df["predicted_group"]
    ) * 100, 2
))

print("Grouped rule accuracy:", round(
    accuracy_score(
        df["actual_group"],
        df["rule_group"]
    ) * 100, 2
))

print("Grouped macro F1:", round(
    f1_score(
        df["actual_group"],
        df["predicted_group"],
        average="macro",
        zero_division=0
    ), 4
))

print("\nFILTERING RESULTS")

for threshold in [0.5, 0.6, 0.7, 0.8]:

    accepted = df[
        (df["prediction_score"] >= threshold)
        & (df["reference_similarity"] >= 0.70)
    ]

    coverage = len(accepted) / len(df)

    accuracy = (
        accepted["correct"].mean()
        if len(accepted) else float("nan")
    )

    print(
        f"Threshold={threshold:.2f} | "
        f"Accepted={len(accepted)}/{len(df)} | "
        f"Coverage={coverage*100:.2f}% | "
        f"Accuracy={accuracy*100:.2f}%"
    )

print("\nREMAINING INCORRECT DIAGNOSES")

print(
    df.loc[~df["correct"], [
        "problem",
        "actual_group",
        "predicted_group",
        "prediction_score"
    ]].to_string(index=False)
)

df.to_csv(
    ROOT / "results/taxonomy_evaluation.csv",
    index=False
)

print("\nEVALUATION COMPLETED")
