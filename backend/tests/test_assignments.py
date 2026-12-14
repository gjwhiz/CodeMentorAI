from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from socket import socket
from threading import Event, Thread
from time import monotonic, sleep
from uuid import uuid4

import httpx
import pytest
import uvicorn
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from codementorai import cli
from codementorai.assignments import runner
from codementorai.auth.models import utc_now
from codementorai.main import create_app
from test_classrooms import archive, class_path, enrol, make_classroom, patch_user, people  # noqa: F401

META = {"title": "Double an integer", "description": "Read an integer and print twice its value.",
        "language": "python", "tags": ["arithmetic", "input-output"]}
PYTHON = "print(2 * int(input()))"
C = '#include <stdio.h>\nint main(void) { int n; if (scanf("%d", &n) != 1) return 1; printf("%d\\n", 2*n); }'
PUBLIC = {"position": 1, "visibility": "public", "input": "3", "expected_output": "6"}
HIDDEN = {"position": 2, "visibility": "hidden", "input": "19387", "expected_output": "38774"}


def must(response, status):
    assert response.status_code == status, response.text
    if status != 204:
        return response.json()


def setup_assignment(api, classroom, headers, **metadata):
    root = class_path(classroom) + "/assignments"
    created = must(api.post(root, headers=headers, json=META | metadata), 201)
    assignment = f"{root}/{created['id']}"
    return root, assignment, f"{assignment}/versions/{created['version_id']}"


def configure(api, version, headers, source=PYTHON):
    for case in (PUBLIC, HIDDEN):
        must(api.post(version + "/tests", headers=headers, json=case), 201)
    return must(api.post(version + "/references", headers=headers, json={"source_code": source}), 201)


def passing(language, source, case, timeout):
    return runner.CaseResult(position=case.position, status="passed")


@pytest.fixture
def actors(api, people):
    teacher = people["Teacher"]
    classroom = make_classroom(api, teacher)
    must(enrol(api, teacher, classroom, people["Student"]), 201)
    return classroom, {name: person["headers"] for name, person in people.items()}


def test_access_search_metadata_and_scope(api, actors):
    classroom, headers = actors
    root, assignment, version = setup_assignment(api, classroom, headers["Teacher"])
    for role in ("Student", "Admin"):
        must(api.post(root, headers=headers[role], json=META), 403)
        must(api.patch(version, headers=headers[role], json={"title": "Denied"}), 403)
    must(api.get(assignment, headers=headers["Other"]), 404)
    must(api.get(assignment, headers=headers["Second"]), 404)
    must(api.get(assignment, headers=headers["Student"]), 404)
    assert must(api.get(root, headers=headers["Student"]), 200) == []
    assert must(api.get(assignment, headers=headers["Admin"]), 200)["title"] == META["title"]
    updated = must(api.patch(version, headers=headers["Teacher"], json={
        "title": "Array arithmetic", "tags": ["arrays"], "starter_code": "# Start",
    }), 200)
    assert updated["tags"] == ["arrays"] and updated["starter_code"] == "# Start"
    assert must(api.get(root, headers=headers["Teacher"], params={"q": "ARRAY", "limit": 1}), 200)[0]["title"] == "Array arithmetic"
    assert must(api.get(root, headers=headers["Teacher"], params={"q": "%"}), 200) == []
    assert must(api.get(root, headers=headers["Teacher"], params={"offset": 1}), 200) == []
    assert must(api.get(assignment + "/versions", headers=headers["Teacher"]), 200)[0]["version_id"] == updated["version_id"]


def test_nested_children_and_editing(api, actors):
    classroom, headers = actors
    teacher = headers["Teacher"]
    _, _, first = setup_assignment(api, classroom, teacher)
    _, _, second = setup_assignment(api, classroom, teacher)
    case = must(api.post(first + "/tests", headers=teacher, json=PUBLIC), 201)
    ref = must(api.post(first + "/references", headers=teacher, json={"source_code": PYTHON}), 201)
    must(api.post(first + "/tests", headers=teacher, json=PUBLIC), 409)
    must(api.patch(first, headers=teacher, json={"language": "c"}), 409)
    for suffix, payload in ((f"/tests/{case['id']}", HIDDEN),
                            (f"/references/{ref['id']}", {"source_code": "print(0)"})):
        must(api.put(second + suffix, headers=teacher, json=payload), 404)
        must(api.delete(second + suffix, headers=teacher), 404)
        must(api.put(first + suffix, headers=teacher, json=payload), 200)
        must(api.delete(first + suffix, headers=teacher), 204)
    must(api.patch(first, headers=teacher, json={"language": "c"}), 200)
    other = make_classroom(api, {"headers": teacher})
    must(api.get(first.replace(classroom["id"], other["id"]), headers=teacher), 404)
    must(api.get(first.rsplit("/", 1)[0] + f"/{uuid4()}", headers=teacher), 404)


def test_publish_clone_confidentiality_and_archive(api, actors, people, database, monkeypatch):
    monkeypatch.setattr(runner, "execute", passing)
    classroom, headers = actors
    teacher, student = headers["Teacher"], headers["Student"]
    past = (utc_now() - timedelta(days=1)).isoformat()
    root, assignment, version = setup_assignment(api, classroom, teacher, deadline=past)
    configure(api, version, teacher)
    must(api.post(version + "/publish", headers=teacher), 409)
    must(api.post(version + "/validate", headers=student), 403)
    must(api.post(version + "/validate", headers=teacher), 200)
    published = must(api.post(version + "/publish", headers=teacher), 200)
    assert published["status"] == "published"
    must(api.patch(version, headers=teacher, json={"title": "Changing history"}), 409)
    with pytest.raises(IntegrityError), database[1].begin() as conn:
        conn.execute(text("UPDATE assignment_test_cases SET input = 'changed' WHERE version_id = :id"),
                     {"id": published["version_id"]})
    fork = must(api.post(version + "/fork", headers=teacher), 201)
    draft = f"{assignment}/versions/{fork['version_id']}"
    assert fork["number"] == 2 and fork["references"][0]["validation_status"] == "pending"
    must(api.post(version + "/fork", headers=teacher), 409)
    must(api.patch(draft, headers=teacher, json={"title": "Draft-only term"}), 200)
    must(api.get(draft, headers=student), 404)
    assert must(api.get(root, headers=student, params={"q": "Draft-only"}), 200) == []
    response = api.get(assignment, headers=student)
    public = must(response, 200)
    assert response.headers["cache-control"] == "no-store"
    assert public["version_id"] == published["version_id"] and public["deadline"]
    assert public["public_examples"] == [{k: PUBLIC[k] for k in ("position", "input", "expected_output")}]
    for private in (HIDDEN["input"], HIDDEN["expected_output"], "source_code", "validation_status",
                    "configuration_generation", "test_cases", "references", "Draft-only"):
        assert private not in response.text
    assert len(must(api.get(assignment + "/versions", headers=student), 200)) == 1
    must(api.post(draft + "/validate", headers=teacher), 200)
    must(api.post(draft + "/publish", headers=teacher), 200)
    assert must(api.get(version, headers=student), 200)["title"] == META["title"]
    must(api.post(assignment + "/archive", headers=teacher), 200)
    assert must(api.get(assignment, headers=student), 200)["status"] == "archived"
    must(api.post(draft + "/fork", headers=teacher), 409)
    must(archive(api, people["Teacher"], classroom), 200)
    must(api.post(root, headers=teacher, json=META), 409)
    must(api.get(assignment, headers=student), 200)
    must(api.delete(class_path(classroom) + f"/members/{people['Student']['id']}", headers=teacher), 204)
    must(api.get(version, headers=student), 404)


@pytest.mark.parametrize("failure", ["wrong_answer", "timeout", "offline"])
def test_failed_validation(api, actors, monkeypatch, failure):
    classroom, headers = actors
    teacher = headers["Teacher"]
    _, _, version = setup_assignment(api, classroom, teacher)
    configure(api, version, teacher)

    def outcome(language, source, case, timeout):
        if failure == "offline":
            raise runner.unavailable()
        return runner.CaseResult(position=case.position, status=failure)

    monkeypatch.setattr(runner, "execute", outcome)
    actual = must(api.post(version + "/validate", headers=teacher), 503 if failure == "offline" else 200)
    if failure != "offline":
        assert actual["references"][0]["validation_status"] == "failed"
        assert [case["status"] for case in actual["references"][0]["cases"]] == [failure, failure]
    must(api.post(version + "/publish", headers=teacher), 409)


def test_concurrent_validation_discards_edited_configuration(api, actors, monkeypatch):
    classroom, headers = actors
    teacher = headers["Teacher"]
    _, _, version = setup_assignment(api, classroom, teacher)
    ref = configure(api, version, teacher)
    entered, resume = Event(), Event()

    def blocked(*args):
        entered.set()
        assert resume.wait(5)
        return passing(*args)

    monkeypatch.setattr(runner, "execute", blocked)
    with ThreadPoolExecutor(max_workers=2) as pool:
        validating = pool.submit(api.post, version + "/validate", headers=teacher)
        try:
            assert entered.wait(5)
            must(api.post(version + "/validate", headers=teacher), 429)
            editing = pool.submit(api.put, version + f"/references/{ref['id']}",
                                  headers=teacher, json={"source_code": "print(0)"})
            must(editing.result(timeout=3), 200)
        finally:
            resume.set()
        stale = must(validating.result(timeout=5), 409)
    assert stale["error"]["code"] == "validation_stale"
    assert must(api.get(version, headers=teacher), 200)["references"][0]["validation_status"] == "pending"


def test_validation_rechecks_deactivated_teacher(api, actors, people, monkeypatch):
    classroom, headers = actors
    teacher = headers["Teacher"]
    _, _, version = setup_assignment(api, classroom, teacher)
    configure(api, version, teacher)

    def deactivate_during_execution(language, cases, refs):
        must(patch_user(api, people["Admin"], people["Teacher"], is_active=False), 200)
        return [runner.ReferenceResult(
            reference_id=ref.id, validation_status="passed",
            cases=[passing(language, ref.source_code, case, 1) for case in cases],
        ) for ref in refs]

    monkeypatch.setattr(runner, "validate", deactivate_during_execution)
    must(api.post(version + "/validate", headers=teacher), 401)
    saved = must(api.get(version, headers=headers["Admin"]), 200)
    assert saved["references"][0]["validation_status"] == "pending"


def test_concurrent_edit_and_publication(api, actors, monkeypatch):
    classroom, headers = actors
    teacher = headers["Teacher"]
    _, _, version = setup_assignment(api, classroom, teacher)
    ref = configure(api, version, teacher)
    monkeypatch.setattr(runner, "execute", passing)
    must(api.post(version + "/validate", headers=teacher), 200)
    with ThreadPoolExecutor(max_workers=2) as pool:
        edit = pool.submit(api.put, version + f"/references/{ref['id']}", headers=teacher,
                           json={"source_code": "print(0)"})
        publish = pool.submit(api.post, version + "/publish", headers=teacher)
        assert sorted([edit.result(timeout=5).status_code, publish.result(timeout=5).status_code]) == [200, 409]
    saved = must(api.get(version, headers=teacher), 200)
    if saved["status"] == "published":
        assert saved["references"][0]["source_code"] == PYTHON
    else:
        assert saved["references"][0]["validation_status"] == "pending"


def test_input_limits_and_migration(api, actors, database, alembic_config):
    classroom, headers = actors
    teacher = headers["Teacher"]
    root, _, version = setup_assignment(api, classroom, teacher)
    for invalid in ({"title": "\x00"}, {"title": "x" * 161}, {"deadline": "2026-12-14T08:30:00"},
                    {"tags": ["same", "same"]}, {"starter_code": "x" * 20001}):
        must(api.patch(version, headers=teacher, json=invalid), 422)
    must(api.get(root, headers=teacher, params={"offset": 10001}), 422)
    must(api.patch(version, headers=teacher, content=b"x" * (128 * 1024 + 1)), 413)
    command.downgrade(alembic_config, "0004")
    with database[1].connect() as conn:
        assert conn.scalar(text("SELECT to_regclass('public.assignment_versions')")) is None
        assert conn.scalar(text("SELECT count(*) FROM classrooms")) == 1
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)
    cli.configure_local_runtime(database[0])
    must(api.get("/api/v1/ready"), 200)


def test_real_http_and_piston_both_languages(actors, database):
    classroom, headers = actors
    server = uvicorn.Server(uvicorn.Config(create_app(database[0]), log_level="warning", access_log=False))
    with socket() as listener:
        listener.bind(("127.0.0.1", 0))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 5
            while not server.started and monotonic() < deadline:
                sleep(0.02)
            assert server.started
            with httpx.Client(base_url=f"http://127.0.0.1:{listener.getsockname()[1]}", timeout=20) as client:
                must(client.get("/api/v1/ready"), 200)
                for language, source in (("python", PYTHON), ("c", C)):
                    _, assignment, version = setup_assignment(client, classroom, headers["Teacher"], language=language)
                    configure(client, version, headers["Teacher"], source)
                    if language == "python":
                        must(client.post(version + "/references", headers=headers["Teacher"],
                                         json={"source_code": "print(0)"}), 201)
                    results = must(client.post(version + "/validate", headers=headers["Teacher"]), 200)
                    assert len(results["references"][0]["cases"]) == 2
                    assert results["references"][0]["validation_status"] == "passed"
                    if language == "python":
                        assert results["references"][1]["validation_status"] == "failed"
                        assert [case["status"] for case in results["references"][1]["cases"]] == [
                            "wrong_answer", "wrong_answer",
                        ]
                    must(client.post(version + "/publish", headers=headers["Teacher"]), 200)
                    response = client.get(assignment, headers=headers["Student"])
                    assert must(response, 200)["language"] == language
                    assert "source_code" not in response.text and HIDDEN["input"] not in response.text
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            assert not thread.is_alive()
