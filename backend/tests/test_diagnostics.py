from concurrent.futures import ThreadPoolExecutor
import json
from socket import socket
import subprocess
from threading import Thread
from time import monotonic, sleep
from uuid import UUID

import httpx
import pytest
import uvicorn
from alembic import command
from sqlalchemy import text

from codementorai import cli
from codementorai.assignments import runner
from codementorai.diagnostics import adapter, service
from codementorai.diagnostics.models import Diagnosis
from codementorai.main import create_app
from codementorai.submissions import worker
from test_assignments import must, setup_assignment
from test_classrooms import class_path, enrol, make_classroom, people  # noqa: F401
from test_submissions import ROOT, created, prepared, publish, runtime, submit  # noqa: F401

REFERENCE = "a=list(map(int,input().split()))\ns=0\nfor x in a:\n    s+=x\nprint(s)"
WRONG = REFERENCE.replace("s=0", "s=5")
SAFE_PUBLIC = {"position": 1, "visibility": "public", "input": "1 2 3", "expected_output": "6"}
PRIVATE = {"position": 2, "visibility": "hidden", "input": "20 17244", "expected_output": "17264"}


def policy(client, classroom, teacher, enabled=True):
    return client.put(class_path(classroom) + "/ml-assistance", json={"enabled": enabled},
                      headers=teacher["headers"])


def feedback_path(submission_id, suffix):
    return f"{ROOT}/{submission_id}/{suffix}"


def finish_grade(runtime, verdict="wrong_answer"):
    work = worker.claim(runtime)
    assert work is not None
    assert worker.finish(runtime, work, [
        runner.Execution(case.position, verdict, "stdout-sentinel", "stderr-sentinel")
        for case in work.cases
    ])
    return work.submission_id


@pytest.mark.parametrize(("grade", "language", "gate", "label", "status"), [
    ("passed", "python", True, "correct", "available"),
    ("compile_error", "python", True, "syntax_error", "available"),
    ("runtime_error", "python", True, "runtime_error", "available"),
    ("timeout", "python", True, "timeout", "available"),
    ("wrong_answer", "c", True, "unknown", "fallback"),
    ("wrong_answer", "python", False, "unknown", "fallback"),
])
def test_bypass_and_deterministic_routing(api, people, runtime, monkeypatch, grade, language, gate, label, status):
    from test_assignments import passing

    monkeypatch.setattr(runner, "execute", passing)
    classroom, _, _, payload = publish(api, people, language)
    must(policy(api, classroom, people["Teacher"]), 200)
    accepted = must(submit(api, people["Student"], payload), 202)

    def forbidden(*args):
        pytest.fail("This route must bypass the adapter.")

    monkeypatch.setattr(adapter, "infer", forbidden)
    finish_grade(runtime, grade)
    headers = people["Student"]["headers"]
    assert must(api.get(feedback_path(accepted["id"], "diagnostic"), headers=headers), 200)["status"] == "processing"
    assert service.process_one(runtime, gate)
    response = must(api.get(feedback_path(accepted["id"], "feedback"), headers=headers), 200)
    assert response["category"] == label and response["status"] == status and not response["advisory"]
    if grade == "passed":
        assert not response["next_hint_available"] and "passed" in response["message"]


@pytest.mark.parametrize("reason", ["low_prediction_score", "low_reference_similarity",
                                    "adapter_unavailable", "adapter_timeout", "invalid_response"])
def test_fallback_preserves_grade(api, people, runtime, prepared, monkeypatch, reason):
    classroom, _, _, _ = prepared
    must(policy(api, classroom, people["Teacher"]), 200)
    accepted = created(api, people, prepared)
    sid = finish_grade(runtime)
    headers = people["Student"]["headers"]
    before = must(api.get(f"{ROOT}/{sid}", headers=headers), 200)
    def failed_inference(*args):
        assert runtime.engine.pool.checkedout() == 0
        return adapter.fallback(reason)

    monkeypatch.setattr(adapter, "infer", failed_inference)
    assert service.process_one(runtime, True)
    assert before == must(api.get(f"{ROOT}/{sid}", headers=headers), 200)
    body = must(api.get(feedback_path(accepted["id"], "feedback"), headers=headers), 200)
    assert body["status"] == "fallback" and body["category"] == "unknown"
    assert reason not in json.dumps(body)
    with runtime.session() as db:
        assert db.get(Diagnosis, sid).reason == reason


@pytest.mark.parametrize("missing", ["reference", "evidence", "truncated"])
def test_missing_input_fallback(api, people, runtime, prepared, database, monkeypatch, missing):
    classroom, _, _, _ = prepared
    must(policy(api, classroom, people["Teacher"]), 200)
    data = created(api, people, prepared)
    sid = finish_grade(runtime)

    def forbidden(*args):
        pytest.fail("Missing input must bypass inference.")

    monkeypatch.setattr(adapter, "infer", forbidden)
    if missing == "reference":
        # Simulate an absent legacy reference in this disposable database.
        with database[1].begin() as conn:
            conn.execute(text("ALTER TABLE reference_solutions DISABLE TRIGGER assignment_child_immutable"))
            try:
                conn.execute(text("DELETE FROM reference_solutions WHERE version_id = :id"),
                             {"id": data["version_id"]})
            finally:
                conn.execute(text("ALTER TABLE reference_solutions ENABLE TRIGGER assignment_child_immutable"))
    elif missing == "evidence":
        with database[1].begin() as conn:
            conn.execute(text("DELETE FROM submission_test_results WHERE submission_id = :id AND position=1"),
                         {"id": sid})
    else:
        with database[1].begin() as conn:
            conn.execute(text("UPDATE submission_test_results SET stdout = repeat('x', 2048) "
                              "WHERE submission_id = :id AND position=1"), {"id": sid})
    assert service.process_one(runtime, True)
    with runtime.session() as db:
        expected = "truncated_evidence" if missing == "truncated" else f"missing_{missing}"
        assert db.get(Diagnosis, sid).reason == expected


def test_claim_fencing_version_binding_and_opt_out(api, people, prepared, runtime, database):
    classroom, assignment, version, _ = prepared
    teacher = people["Teacher"]
    must(policy(api, classroom, teacher), 200)
    created(api, people, prepared)
    sid = finish_grade(runtime)
    fork = must(api.post(version + "/fork", headers=teacher["headers"]), 201)
    draft = assignment + "/versions/" + fork["version_id"]
    ref = fork["references"][0]
    must(api.put(draft + "/references/" + ref["id"], headers=teacher["headers"],
                 json={"source_code": "print(6)"}), 200)
    must(api.post(draft + "/validate", headers=teacher["headers"]), 200)
    must(api.post(draft + "/publish", headers=teacher["headers"]), 200)
    with ThreadPoolExecutor(max_workers=2) as pool:
        work, = [claim for claim in pool.map(lambda _: service.claim(runtime, True), range(2)) if claim]
    assert work.references == ("print(2 * int(input()))",)
    with database[1].begin() as conn:
        conn.execute(text("UPDATE submission_diagnoses SET lease_until = clock_timestamp() - interval '1 second' "
                          "WHERE submission_id=:id"), {"id": sid})
    outcome = adapter.Outcome("initialization", "thresholds_met", advisory=True,
                              prediction_score=.99, reference_similarity=.99)
    assert not service.finalize(runtime, work, outcome)
    retried = service.claim(runtime, True)
    assert retried.token != work.token
    must(policy(api, classroom, teacher, False), 200)
    assert service.finalize(runtime, retried, outcome)
    assert not service.finalize(runtime, retried, outcome)
    with runtime.session() as db:
        row = db.get(Diagnosis, sid)
        assert row.status == "fallback" and row.reason == "assistance_disabled"


def test_policy_and_hint_authorization(api, people, prepared, runtime):
    classroom, _, _, _ = prepared
    teacher, student = people["Teacher"], people["Student"]
    assert not must(policy(api, classroom, teacher), 200)["effective"]
    must(policy(api, classroom, people["Other"]), 404)
    must(policy(api, classroom, student), 403)
    must(policy(api, classroom, people["Admin"]), 403)
    must(api.get(class_path(classroom) + "/ml-assistance", headers=people["Admin"]["headers"]), 200)

    accepted = created(api, people, prepared)
    finish_grade(runtime)
    assert service.process_one(runtime, False)
    path = feedback_path(accepted["id"], "hints/3")
    must(enrol(api, teacher, classroom, people["Second"]), 201)
    for role in ("Second", "Other"):
        must(api.get(path, headers=people[role]["headers"]), 404)
    response = api.get(path, headers=student["headers"])
    body = must(response, 200)
    assert set(body["evidence"]) == {"input", "expected_output"}
    assert "stdout-sentinel" not in response.text and "stderr-sentinel" not in response.text
    assert "19387" not in response.text and "print(" not in response.text
    must(api.get(path, headers=teacher["headers"]), 200)
    must(api.get(path, headers=people["Admin"]["headers"]), 200)
    must(api.get(feedback_path(accepted["id"], "hints/4"), headers=student["headers"]), 422)
    must(api.delete(class_path(classroom) + f"/members/{student['id']}", headers=teacher["headers"]), 204)
    must(api.get(path, headers=student["headers"]), 404)


def test_adapter_protocol_and_resource_failure(monkeypatch):
    def timeout(*args, **kwargs):
        assert kwargs["timeout"] == adapter.WALL_SECONDS
        assert "AUTH_JWT_SECRET" not in kwargs["env"]
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(adapter.subprocess, "run", timeout)
    assert adapter.infer("x", ("y",), ({},)).reason == "adapter_timeout"

    def invalid(*args, **kwargs):
        kwargs["stdout"].write(b'{"not-an-outcome":true}')
        return subprocess.CompletedProcess(args[0], 0)

    monkeypatch.setattr(adapter.subprocess, "run", invalid)
    assert adapter.infer("x", ("y",), ({},)).reason == "invalid_response"

    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(adapter.subprocess, "run", missing)
    assert adapter.infer("x", ("y",), ({},)).reason == "adapter_unavailable"
    for reason, prediction, similarity in (("low_prediction_score", .49, .9),
                                           ("low_reference_similarity", .9, .69)):
        data = json.dumps(dict(reason=reason, category="unknown", advisory=False, ml_used=True,
                               prediction_score=prediction, reference_similarity=similarity)).encode()
        assert adapter.parse_response(data).reason == reason
    for score, similarity in ((.49, .9), (.9, .69)):
        with pytest.raises(ValueError):
            adapter.parse_response(json.dumps(dict(
                reason="thresholds_met", category="initialization", advisory=True, ml_used=True,
                prediction_score=score, reference_similarity=similarity,
            )).encode())


def test_diagnostic_migration_backfill(api, people, prepared, runtime, database, alembic_config):
    created(api, people, prepared)
    sid = finish_grade(runtime)
    command.downgrade(alembic_config, "0006")
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)
    cli.configure_local_runtime(database[0])
    with runtime.session() as db:
        assert db.get(Diagnosis, sid).status == "queued"
    must(api.get("/api/v1/ready"), 200)


def test_live_http_real_model_and_piston(people, database, runtime, monkeypatch):
    settings = database[0].model_copy(update={"ml_assistance_enabled": True})
    server = uvicorn.Server(uvicorn.Config(create_app(settings), log_level="warning", access_log=False))
    student, teacher = people["Student"], people["Teacher"]
    with socket() as listener:
        listener.bind(("127.0.0.1", 0))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 6
            while not server.started and monotonic() < deadline:
                sleep(.02)
            assert server.started
            with httpx.Client(base_url=f"http://127.0.0.1:{listener.getsockname()[1]}", timeout=10) as client:
                classroom = make_classroom(client, teacher)
                must(enrol(client, teacher, classroom, student), 201)
                assert must(policy(client, classroom, teacher), 200)["effective"]
                _, assignment, version = setup_assignment(client, classroom, teacher["headers"])
                for case in (SAFE_PUBLIC, PRIVATE):
                    must(client.post(version + "/tests", json=case, headers=teacher["headers"]), 201)
                must(client.post(version + "/references", json={"source_code": REFERENCE}, headers=teacher["headers"]), 201)
                must(client.post(version + "/validate", headers=teacher["headers"]), 200)
                must(client.post(version + "/publish", headers=teacher["headers"]), 200)
                payload = {"classroom_id": classroom["id"], "assignment_id": assignment.rsplit("/", 1)[-1],
                           "language": "python"}
                results = []
                for source in (WRONG, REFERENCE):
                    submission = must(submit(client, student, payload | {"source_code": source}), 202)
                    assert worker.process_one(runtime) and service.process_one(runtime, True)
                    results.append(submission["id"])
                hints = [must(client.get(feedback_path(results[0], f"hints/{level}"), headers=student["headers"]), 200)
                         for level in (1, 2, 3)]
                assert all(item["advisory"] and item["status"] == "available" for item in hints)
                assert len({item["message"] for item in hints}) == 3
                assert hints[2]["evidence"] == {"input": SAFE_PUBLIC["input"], "expected_output": SAFE_PUBLIC["expected_output"]}
                assert PRIVATE["input"] not in json.dumps(hints)
                assert "prediction_score" not in json.dumps(hints)
                with runtime.session() as db:
                    row = db.get(Diagnosis, UUID(results[0]))
                    print("Real frozen case:", row.category, row.prediction_score, row.reference_similarity)
                    assert row.ml_used and row.model_version == "0.1.0"
                assert must(client.get(feedback_path(results[1], "diagnostic"), headers=student["headers"]), 200)["category"] == "correct"

                _, _, _, c = publish(client, people, "c")
                attempt = must(submit(client, student, c | {"source_code": "int main(void) { return 0; }"}), 202)
                assert worker.process_one(runtime) and service.process_one(runtime, True)
                assert must(client.get(feedback_path(attempt["id"], "feedback"), headers=student["headers"]), 200)["status"] == "fallback"

                with monkeypatch.context() as disabled:
                    def unexpected_inference(*args):
                        pytest.fail("Disabled diagnostics invoked the frozen model.")

                    disabled.setattr(adapter, "infer", unexpected_inference)
                    attempt = must(submit(client, student, payload | {"source_code": WRONG}), 202)
                    assert worker.process_one(runtime) and service.process_one(runtime, False)
                    feedback = must(client.get(feedback_path(attempt["id"], "feedback"), headers=student["headers"]), 200)
                    assert feedback["status"] == "fallback" and not feedback["advisory"]

                def no_process(*args, **kwargs):
                    raise FileNotFoundError

                monkeypatch.setattr(adapter.subprocess, "run", no_process)
                attempt = must(submit(client, student, payload | {"source_code": WRONG}), 202)
                assert worker.process_one(runtime) and service.process_one(runtime, True)
                sid = attempt["id"]
                assert must(client.get(feedback_path(sid, "feedback"), headers=student["headers"]), 200)["status"] == "fallback"
                grade = must(client.get(f"{ROOT}/{sid}", headers=student["headers"]), 200)
                assert grade["status"] == "completed" and grade["score"] == 0
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            assert not thread.is_alive()
