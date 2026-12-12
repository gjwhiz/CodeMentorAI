
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

df = pd.read_csv(
    ROOT / "results/challenge_retest.csv"
)

df["ml_correct"] = (
    df["expected"] == df["prediction"]
)

df["rule_correct"] = (
    df["expected"] == df["rule_prediction"]
)

df["agreement"] = (
    df["prediction"] == df["rule_prediction"]
)

print("=" * 60)
print("INCORRECT ML PREDICTIONS")

print(
    df.loc[~df["ml_correct"]].to_string(index=False)
)

print("\nCORRECT ML PREDICTIONS")

print(
    df.loc[df["ml_correct"]].to_string(index=False)
)

print("\n" + "=" * 60)
print("MODEL AND RULE AGREEMENT")

print("Agreement:", df["agreement"].sum())
print("Disagreement:", (~df["agreement"]).sum())

agreed = df[df["agreement"]]

if len(agreed):
    print(
        "Agreement accuracy:",
        round(agreed["ml_correct"].mean() * 100, 2)
    )

print("\n" + "=" * 60)
print("THRESHOLD ANALYSIS")

rows = []

for probability in [0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:

    for similarity in [0.0, 0.7, 0.8, 0.85, 0.9]:

        for agreement_required in [False, True]:

            mask = (
                (df["prediction_score"] >= probability)
                & (df["reference_similarity"] >= similarity)
            )

            if agreement_required:
                mask = mask & df["agreement"]

            accepted = df[mask]

            if len(accepted) == 0:
                continue

            rows.append({
                "probability": probability,
                "similarity": similarity,
                "agreement_required": agreement_required,
                "accepted": len(accepted),
                "coverage": round(
                    len(accepted) / len(df) * 100, 2
                ),
                "accuracy": round(
                    accepted["ml_correct"].mean() * 100, 2
                )
            })

results = pd.DataFrame(rows)

results = results.sort_values(
    ["accuracy", "coverage"],
    ascending=False
)

print(results.head(20).to_string(index=False))

print("\n" + "=" * 60)
print("TARGET CHECK")

qualified = results[
    (results["accuracy"] >= 90)
    & (results["coverage"] >= 70)
]

if len(qualified):
    print(qualified.to_string(index=False))
else:
    print("No tested configuration meets both targets.")

output = ROOT / "results/threshold_analysis.csv"

results.to_csv(output, index=False)

print("\nSaved to:", output)
