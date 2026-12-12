
import sys
import ast
import json
import types
import hashlib
import logging
import joblib
import pandas as pd

from pathlib import Path
from threading import RLock

ROOT = Path(__file__).resolve().parent.parent
FROZEN = ROOT / "models/frozen_v1"

LOGGER = logging.getLogger(__name__)

# Verify frozen model integrity

for line in (FROZEN / "SHA256SUMS").read_text().splitlines():

    digest, filename = line.split(maxsplit=1)

    path = FROZEN / filename.strip()

    actual = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    if actual != digest:
        raise RuntimeError(
            f"Frozen artifact changed: {filename}"
        )


# Load archived feature extraction modules

sys.path.insert(0, str(FROZEN / "scripts"))

reference_selector = types.ModuleType(
    "reference_selector"
)

path = FROZEN / "scripts/reference_selector.py"

source = path.read_text().replace(
    "data/raw/multi_references.json",
    "data/multi_references.json"
)

reference_selector.__file__ = str(path)

sys.modules["reference_selector"] = reference_selector

exec(
    compile(source, str(path), "exec"),
    reference_selector.__dict__
)

from multi_features import build_features

# Load the verified frozen model

MODEL = joblib.load(
    FROZEN / "multi_candidate.joblib"
)

FEATURE_CONFIG = json.loads(
    (FROZEN / "multi_candidate_features.json").read_text()
)

CONFIG = json.loads(
    (FROZEN / "diagnostic_config.json").read_text()
)

COLUMNS = FEATURE_CONFIG["columns"]

CATEGORY_MAP = CONFIG["category_map"]

TRAINING_REFERENCES = json.loads(
    (FROZEN / "data/multi_references.json").read_text()
)

MODEL_LOCK = RLock()


def diagnose(
    problem_family,
    source_code,
    test_results,
    language="python",
    references=None
):

    response = {
        "category": "unknown",
        "raw_prediction": None,
        "prediction_score": None,
        "reference_similarity": None,
        "selected_reference": None,
        "advisory": False,
        "ml_used": False,
        "reason": ""
    }

    if not test_results:

        response["reason"] = "no_test_results"

        return response

    if not all(
        test.get("executed")
        for test in test_results
    ):

        response["reason"] = "execution_failure"

        return response

    if all(
        test.get("passed")
        for test in test_results
    ):

        response["category"] = "correct"
        response["reason"] = "all_tests_passed"

        return response

    if language.lower() != "python":

        response["reason"] = "unsupported_language"

        return response

    available = (
        TRAINING_REFERENCES
        if references is None
        else references
    )

    if problem_family not in available:

        response["reason"] = "missing_reference"

        return response

    if not source_code.strip():

        response["reason"] = "empty_source"

        return response

    if len(source_code) > 20000:

        response["reason"] = "source_too_large"

        return response

    try:

        ast.parse(source_code)

        with MODEL_LOCK:

            previous = reference_selector.REFERENCES

            try:

                reference_selector.REFERENCES = available

                row, selected = build_features({
                    "problem_family": problem_family,
                    "source_code": source_code,
                    "test_results": test_results
                })

                X = pd.DataFrame([row])[COLUMNS]

                prediction = MODEL.predict(X)[0]

                score = float(
                    MODEL.predict_proba(X).max()
                )

            finally:

                reference_selector.REFERENCES = previous

        similarity = float(selected["score"])

        response.update({
            "raw_prediction": str(prediction),
            "prediction_score": score,
            "reference_similarity": similarity,
            "selected_reference":
                selected["reference_id"],
            "ml_used": True
        })

        if score < CONFIG["prediction_threshold"]:

            response["reason"] = "low_prediction_score"

            return response

        if similarity < CONFIG[
            "reference_similarity_threshold"
        ]:

            response["reason"] = "low_reference_similarity"

            return response

        category = CATEGORY_MAP.get(
            prediction,
            "unknown"
        )

        response["category"] = category

        response["advisory"] = (
            category != "unknown"
        )

        response["reason"] = (
            "thresholds_met"
            if category != "unknown"
            else "unmapped_category"
        )

    except SyntaxError:

        response["reason"] = "invalid_python_syntax"

    except Exception:

        LOGGER.exception("ML inference failed")

        response["reason"] = "inference_failure"

    return response
