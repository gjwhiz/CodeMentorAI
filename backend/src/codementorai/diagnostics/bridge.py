"""Isolated entry point run by the existing frozen ML virtual environment."""

import hashlib
import json
import resource
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
MAX_REQUEST = 1536 * 1024
MANIFEST_DIGEST = "1af456b70e8f7fa904a543b7b70d0e59942550303d67eb50157f386fab8e656b"


def main() -> None:
    resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))
    resource.setrlimit(resource.RLIMIT_STACK, (8 * 1024**2,) * 2)

    data = sys.stdin.buffer.read(MAX_REQUEST + 1)
    if len(data) > MAX_REQUEST:
        raise ValueError("Request exceeds model adapter limit.")
    request = json.loads(data)
    source, references, tests = request["source"], request["references"], request["cases"]
    if (not isinstance(source, str) or not 1 <= len(source) <= 20000 or
            not 1 <= len(references) <= 3 or not 1 <= len(tests) <= 20 or
            any(not isinstance(ref, str) or not 1 <= len(ref) <= 20000 for ref in references)):
        raise ValueError("Invalid model adapter request.")

    manifest = ROOT / "ml/models/frozen_v1/SHA256SUMS"
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != MANIFEST_DIGEST:
        raise ValueError("Unexpected frozen manifest.")
    # The frozen module verifies all files against this pinned manifest before joblib.load.
    sys.path.insert(0, str(ROOT / "ml/scripts"))
    from inference import diagnose

    exact_references = {"published": {"solutions": [
        {"reference_id": str(index), "source_code": ref}
        for index, ref in enumerate(references, 1)
    ]}}
    result = diagnose("published", source, tests, references=exact_references)
    print(json.dumps({key: result[key] for key in (
        "category", "advisory", "ml_used", "reason", "prediction_score", "reference_similarity",
    )}, allow_nan=False))


if __name__ == "__main__":
    main()
