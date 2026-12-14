import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryFile

from codementorai.diagnostics.bridge import MAX_REQUEST, ROOT

WALL_SECONDS = 12
MODEL_VERSION = "0.1.0"
CATEGORIES = {"arithmetic", "control_flow", "initialization", "variable_update", "output_return"}
FALLBACK_REASONS = {
    "low_prediction_score", "low_reference_similarity", "unmapped_category",
    "invalid_python_syntax", "inference_failure", "missing_reference",
}


@dataclass(frozen=True)
class Outcome:
    category: str
    reason: str
    status: str = "available"
    advisory: bool = False
    prediction_score: float | None = None
    reference_similarity: float | None = None

    @property
    def ml_used(self):
        return self.prediction_score is not None


def fallback(reason: str) -> Outcome:
    return Outcome("unknown", reason, "fallback")


def parse_response(raw: bytes) -> Outcome:
    result = json.loads(raw)
    reason = result["reason"]
    scores = result["prediction_score"], result["reference_similarity"]
    advisory, used = result["advisory"], result["ml_used"]
    if type(advisory) is not bool or type(used) is not bool:
        raise ValueError("Invalid outcome flags.")
    if used:
        if not all(type(score) in (int, float) and 0 <= score <= 1 for score in scores):
            raise ValueError("Invalid outcome scores.")
    elif scores != (None, None):
        raise ValueError("Unexpected outcome scores.")
    if (advisory and used and scores[0] >= 0.50 and scores[1] >= 0.70 and
            reason == "thresholds_met" and result["category"] in CATEGORIES):
        return Outcome(result["category"], reason, advisory=True,
                       prediction_score=scores[0], reference_similarity=scores[1])
    if not advisory and result["category"] == "unknown" and reason in FALLBACK_REASONS:
        return Outcome("unknown", reason, "fallback",
                       prediction_score=scores[0], reference_similarity=scores[1])
    raise ValueError("Invalid model outcome.")


def infer(source: str, references: tuple[str, ...], cases: tuple[dict, ...]) -> Outcome:
    payload = json.dumps({"source": source, "references": references, "cases": cases},
                         ensure_ascii=False, separators=(",", ":")).encode()
    if len(payload) > MAX_REQUEST:
        return fallback("input_budget")

    interpreter = ROOT / "ml/venv/bin/python"
    bridge = Path(__file__).with_name("bridge.py")
    # The child inherits neither database settings nor user-controlled Python import settings.
    env = {"PATH": "/usr/bin:/bin", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
           "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "LC_ALL": "C.UTF-8"}
    try:
        with TemporaryFile() as output:
            process = subprocess.run(
                [str(interpreter), "-I", "-B", str(bridge)], input=payload, stdout=output,
                stderr=subprocess.DEVNULL, env=env, cwd=ROOT, timeout=WALL_SECONDS, check=False,
            )
            if process.returncode != 0:
                return fallback("adapter_unavailable")
            output.seek(0)
            data = output.read(4097)
    except subprocess.TimeoutExpired:
        return fallback("adapter_timeout")
    except OSError:
        return fallback("adapter_unavailable")
    if len(data) > 4096:
        return fallback("invalid_response")
    try:
        return parse_response(data)
    except (ValueError, TypeError, KeyError, RecursionError):
        return fallback("invalid_response")
