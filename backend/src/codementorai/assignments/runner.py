"""Bounded synchronous validation against the approved loopback Piston instance."""

import json
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from socket import SHUT_RDWR, socket
from threading import BoundedSemaphore, Timer
from time import monotonic
from uuid import UUID

from codementorai.api.errors import ApiError
from codementorai.assignments.schemas import CaseResult, ReferenceResult

RUNTIMES = {"python": ("3.12.0", "main.py"), "c": ("10.2.0", "main.c")}
TOTAL_SECONDS = 45
RESPONSE_LIMIT = 131072
VALIDATION_SLOTS = BoundedSemaphore(1)


@dataclass(frozen=True)
class Case:
    position: int
    input: str
    expected_output: str


@dataclass(frozen=True)
class Reference:
    id: UUID
    source_code: str


def unavailable() -> ApiError:
    return ApiError(503, "runner_unavailable", "Reference execution is unavailable.")


def interrupt_connection(connection_socket: socket) -> None:
    try:
        connection_socket.shutdown(SHUT_RDWR)
    except OSError:
        # The request may already have closed its socket.
        pass


@dataclass(frozen=True)
class Execution:
    position: int
    status: str
    stdout: str
    stderr: str


def bounded_evidence(value: str) -> str:
    return value[:2048].replace("\x00", "\ufffd").encode("utf-8", errors="replace").decode("utf-8")


def execute_case(language: str, source: str, case: Case, timeout: float) -> Execution:
    version, filename = RUNTIMES[language]
    request = json.dumps({
        "language": language,
        "version": version,
        "files": [{"name": filename, "content": source}],
        "stdin": case.input + "\n",
        "compile_timeout": 10000,
        "run_timeout": 2000,
        "compile_memory_limit": 256 * 1024 * 1024,
        "run_memory_limit": 128 * 1024 * 1024,
    })
    connection = HTTPConnection("127.0.0.1", 2000, timeout=timeout)
    deadline = monotonic() + timeout
    timer = None
    try:
        connection.connect()
        # The watchdog also bounds slowly streamed headers or response bodies.
        timer = Timer(max(0, deadline - monotonic()), interrupt_connection, args=(connection.sock,))
        timer.daemon = True
        timer.start()
        connection.request("POST", "/api/v2/execute", request, {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise unavailable()
        raw = response.read(RESPONSE_LIMIT + 1)
        if monotonic() >= deadline or len(raw) > RESPONSE_LIMIT:
            raise unavailable()
        payload = json.loads(raw)
    except (OSError, HTTPException, ValueError):
        raise unavailable() from None
    finally:
        if timer is not None:
            timer.cancel()
        connection.close()

    if not isinstance(payload, dict):
        raise unavailable()
    compiled = payload.get("compile")
    run = payload.get("run")

    def is_stage(stage):
        return (isinstance(stage, dict) and "code" in stage and
                isinstance(stage.get("stdout"), str) and
                isinstance(stage.get("stderr", ""), str) and
                (stage.get("signal") is None or isinstance(stage["signal"], str)) and
                stage.get("status") in (None, "", "TO", "RE", "SG", "OL", "EL") and
                (type(stage["code"]) is int or (
                    stage["code"] is None and (stage.get("signal") or stage.get("status"))
                )))

    def failed(stage):
        return stage["code"] != 0 or stage.get("signal") or stage.get("status")

    if (language == "c" or compiled is not None) and not is_stage(compiled):
        raise unavailable()
    evidence = run
    if compiled is not None and failed(compiled):
        evidence = compiled
        status = "timeout" if compiled.get("status") == "TO" else "compile_error"
    elif not is_stage(run):
        raise unavailable()
    elif run.get("status") == "TO":
        status = "timeout"
    elif failed(run):
        stderr = run.get("stderr", "")
        syntax = stderr.startswith('  File "') and stderr.rstrip().splitlines()[-1].startswith(
            ("SyntaxError:", "IndentationError:", "TabError:")
        )
        status = "compile_error" if language == "python" and syntax else "runtime_error"
    elif run["stdout"].strip() != case.expected_output.strip():
        status = "wrong_answer"
    else:
        status = "passed"
    return Execution(case.position, status, bounded_evidence(evidence["stdout"]),
                     bounded_evidence(evidence.get("stderr", "")))


def execute(language: str, source: str, case: Case, timeout: float) -> CaseResult:
    result = execute_case(language, source, case, timeout)
    return CaseResult(position=result.position, status=result.status)


def validate(language: str, cases: tuple[Case, ...], references: tuple[Reference, ...]) -> list[ReferenceResult]:
    if len(cases) > 20 or len(references) > 3 or any(len(ref.source_code) > 20000 for ref in references):
        raise ValueError("Reference validation bounds exceeded.")
    deadline = monotonic() + TOTAL_SECONDS
    results = []
    for ref in references:
        outcomes = []
        for case in cases:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ApiError(503, "validation_budget_exceeded", "Reference validation exceeded its time budget.")
            outcomes.append(execute(language, ref.source_code, case, min(15, remaining)))
            if monotonic() >= deadline:
                raise ApiError(503, "validation_budget_exceeded", "Reference validation exceeded its time budget.")
        results.append(ReferenceResult(
            reference_id=ref.id,
            validation_status="passed" if all(result.status == "passed" for result in outcomes) else "failed",
            cases=outcomes,
        ))
    return results
