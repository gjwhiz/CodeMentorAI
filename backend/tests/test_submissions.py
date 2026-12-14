from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta
import os
from socket import socket
from subprocess import Popen
import sys
from threading import Event, Thread
from time import monotonic, sleep
from uuid import UUID, uuid4

import httpx
import pytest
import uvicorn
from alembic import command
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from codementorai import cli
from codementorai.assignments import runner
from codementorai.auth.models import User, utc_now
from codementorai.db.session import Database
from codementorai.main import create_app
from codementorai.submissions import service, worker
from codementorai.submissions.models import GradingJob, Submission, TestExecution as StoredCase
from test_assignments import C, HIDDEN, PYTHON, configure, must, passing, setup_assignment
from test_classrooms import archive, class_path, enrol, make_classroom, people  # noqa: F401

ROOT = "/api/v1/submissions"


def publish(api, people, language="python", **metadata):
    teacher = people["Teacher"]["headers"]
    classroom = make_classroom(api, people["Teacher"])
    must(enrol(api, people["Teacher"], classroom, people["Student"]), 201)
    _, assignment, version = setup_assignment(api, classroom, teacher, language=language, **metadata)
    configure(api, version, teacher, PYTHON if language == "python" else C)
    must(api.post(version + "/validate", headers=teacher), 200)
    must(api.post(version + "/publish", headers=teacher), 200)
    payload = {"classroom_id": classroom["id"], "assignment_id": assignment.rsplit("/", 1)[-1],
               "language": language, "source_code": PYTHON if language == "python" else C}
    return classroom, assignment, version, payload


def submit(api, person, payload, key=None):
    return api.post(ROOT, json=payload, headers=person["headers"] | {"Idempotency-Key": key or uuid4().hex})


@pytest.fixture
def prepared(api, people, monkeypatch):
    monkeypatch.setattr(runner, "execute", passing)
    return publish(api, people)


@pytest.fixture
def runtime(database):
    connection = Database(database[0])
    try:
        yield connection
    finally:
        connection.close()


def created(api, people, prepared):
    return must(submit(api, people["Student"], prepared[3]), 202)


def expire(database, submission_id):
    with database[1].begin() as conn:
        conn.execute(text("UPDATE grading_jobs SET lease_until = clock_timestamp() - interval '1 second' "
                          "WHERE submission_id = :id"), {"id": submission_id})


def success(work):
    return [runner.Execution(case.position, "passed", "", "") for case in work.cases]


def test_atomic_idempotent_acceptance_and_exact_version(api, people, prepared, database):
    _, assignment, version, payload = prepared
    student, teacher = people["Student"], people["Teacher"]["headers"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(submit, api, student, payload, "same-key") for _ in range(2)]
        first, second = [future.result(timeout=5) for future in futures]
    accepted = must(first, 202)
    assert must(second, 202)["id"] == accepted["id"]
    assert first.headers["location"] == ROOT + "/" + accepted["id"]
    assert accepted["version_id"] == version.rsplit("/", 1)[-1]
    must(submit(api, student, payload | {"source_code": "print(0)"}, "same-key"), 409)
    with database[1].connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM submissions")) == 1
        assert conn.scalar(text("SELECT count(*) FROM grading_jobs")) == 1
    # Inject failure at job insertion and confirm the earlier flushed submission rolls back.
    with database[1].begin() as conn:
        conn.execute(text("ALTER TABLE grading_jobs ADD CONSTRAINT test_abort_enqueue CHECK (attempts = 3) NOT VALID"))
    try:
        must(submit(api, student, payload, "rolled-back"), 500)
    finally:
        with database[1].begin() as conn:
            conn.execute(text("ALTER TABLE grading_jobs DROP CONSTRAINT test_abort_enqueue"))
    with database[1].connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM submissions")) == 1
    fork = must(api.post(version + "/fork", headers=teacher), 201)
    draft = assignment + "/versions/" + fork["version_id"]
    assert must(submit(api, student, payload), 202)["version_id"] == accepted["version_id"]
    must(api.post(draft + "/validate", headers=teacher), 200)
    must(api.post(draft + "/publish", headers=teacher), 200)
    assert must(submit(api, student, payload), 202)["version_id"] == fork["version_id"]
    assert must(submit(api, student, payload, "same-key"), 202)["version_id"] == accepted["version_id"]
    guarded = payload | {"expected_version_id": accepted["version_id"]}
    assert must(submit(api, student, guarded), 409)["error"]["code"] == "submission_version_changed"
    assert must(submit(api, student, guarded, "same-key"), 202)["version_id"] == accepted["version_id"]
    assert must(submit(api, student, guarded | {"expected_version_id": fork["version_id"]}, "same-key"),
                409)["error"]["code"] == "idempotency_conflict"
    with pytest.raises(IntegrityError), database[1].begin() as conn:
        conn.execute(text("UPDATE submissions SET source_code = 'modified' WHERE id = :id"),
                     {"id": accepted["id"]})


def test_access_archive_deadline_and_input(api, people, prepared):
    classroom, assignment, _, payload = prepared
    student = people["Student"]
    must(submit(api, people["Teacher"], payload), 403)
    must(submit(api, people["Admin"], payload), 403)
    must(submit(api, people["Second"], payload), 404)
    must(submit(api, student, payload | {"assignment_id": str(uuid4())}), 404)
    must(submit(api, student, payload | {"language": "c"}), 422)
    for source in ("", "\x00", "x" * 20001):
        must(submit(api, student, payload | {"source_code": source}), 422)
    must(api.post(ROOT, json=payload, headers=student["headers"]), 422)
    must(api.post(ROOT, content=b"x" * 131073, headers=student["headers"]), 413)
    _, _, _, past = publish(api, people, deadline=(utc_now() - timedelta(seconds=30)).isoformat())
    assert must(submit(api, student, past), 409)["error"]["code"] == "submission_deadline"
    accepted = must(submit(api, student, payload, "before-archive"), 202)
    must(archive(api, people["Teacher"], classroom), 200)
    must(submit(api, student, payload), 409)
    replay = must(submit(api, student, payload, "before-archive"), 202)
    assert replay["id"] == accepted["id"]
    path = ROOT + "/" + accepted["id"]
    must(api.get(path, headers=student["headers"]), 200)
    must(api.delete(class_path(classroom) + f"/members/{student['id']}", headers=people["Teacher"]["headers"]), 204)
    must(api.get(path, headers=student["headers"]), 404)
    must(api.get(path, headers=people["Teacher"]["headers"]), 200)


def test_confidentiality_ownership_and_staff_projection(api, people, prepared, runtime):
    classroom, _, _, _ = prepared
    accepted = created(api, people, prepared)
    work = worker.claim(runtime)
    assert worker.finish(runtime, work, [
        runner.Execution(case.position, "passed" if i == 0 else "wrong_answer",
                         "DO NOT EXPOSE " + case.input, "stderr sentinel")
        for i, case in enumerate(work.cases)
    ])
    assert not worker.finish(runtime, work, success(work))
    must(enrol(api, people["Teacher"], classroom, people["Second"]), 201)
    base = f"{ROOT}/{accepted['id']}"
    for role in ("Second", "Other"):
        must(api.get(base, headers=people[role]["headers"]), 404)
        must(api.get(base + "/results", headers=people[role]["headers"]), 404)
        assert must(api.get(ROOT, headers=people[role]["headers"]), 200) == []
    actual = api.get(base + "/results", headers=people["Student"]["headers"])
    public = must(actual, 200)
    assert public["score"] == 50 and public["verdict"] == "wrong_answer"
    assert len(public["cases"]) == 1
    for hidden in (HIDDEN["input"], HIDDEN["expected_output"], "DO NOT EXPOSE", "stderr sentinel",
                   "source_code", "claim_token", "student_id"):
        assert hidden not in actual.text
    for role in ("Teacher", "Admin"):
        staff = must(api.get(base + "/results", headers=people[role]["headers"]), 200)
        assert staff["student_id"] == people["Student"]["id"]
        assert [row["visibility"] for row in staff["cases"]] == ["public", "hidden"]
    assert len(must(api.get(ROOT, headers=people["Student"]["headers"], params={"assignment_id": accepted["assignment_id"]}), 200)) == 1


def test_results_never_mix_running_summary_with_final_cases(api, people, prepared, runtime):
    accepted = created(api, people, prepared)
    work = worker.claim(runtime)
    with runtime.session() as reader:
        actor = reader.get(User, UUID(people["Student"]["id"]))
        snapshot = reader.get(Submission, UUID(accepted["id"]))
        assert snapshot.status == "running"
        assert worker.finish(runtime, work, success(work))
        stale_read = service.results(reader, actor, snapshot)
        assert stale_read.status == "running" and stale_read.cases == []
    final = must(api.get(f"{ROOT}/{accepted['id']}/results", headers=people["Student"]["headers"]), 200)
    assert final["status"] == "completed" and len(final["cases"]) == 1


def test_claim_recovery_and_fencing(api, people, prepared, runtime, database):
    original = UUID(created(api, people, prepared)["id"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: worker.claim(runtime), range(2)))
    old, = [result for result in results if result is not None]
    assert old.submission_id == original
    expire(database, original)
    assert not worker.finish(runtime, old, success(old))
    with DatabaseInstance(database[0]) as restarted:
        new = worker.claim(restarted)
        assert new.submission_id == old.submission_id and new.token != old.token
        assert not worker.finish(runtime, old, success(old))
        assert worker.finish(restarted, new, success(new))
    with runtime.session() as db:
        assert db.get(GradingJob, original).attempts == 2
        assert len(db.scalars(select(StoredCase)).all()) == 2


@contextmanager
def DatabaseInstance(settings):
    database = Database(settings)
    try:
        yield database
    finally:
        database.close()


def worker_env(settings):
    return os.environ | {
        "POSTGRES_DB": settings.postgres_db,
        "POSTGRES_RUNTIME_USER": settings.postgres_runtime_user,
        "POSTGRES_RUNTIME_PASSWORD": settings.postgres_runtime_password.get_secret_value(),
        "AUTH_JWT_SECRET": settings.auth_jwt_secret.get_secret_value(),
        "AUTH_ORIGIN": settings.auth_origin,
    }


def test_worker_process_interruption(api, people, prepared, runtime, database):
    submission_id = UUID(created(api, people, prepared)["id"])
    program = """
from threading import Event
from codementorai.config import Settings
from codementorai.db.session import Database
from codementorai.submissions.worker import claim
assert claim(Database(Settings())) is not None
Event().wait()
"""
    process = Popen([sys.executable, "-B", "-c", program], env=worker_env(database[0]))
    try:
        deadline = monotonic() + 6
        while monotonic() < deadline:
            assert process.poll() is None
            with runtime.session() as db:
                if db.get(Submission, submission_id).status == "running":
                    break
            sleep(0.05)
        else:
            pytest.fail("Disposable worker did not acquire the expected claim.")
    finally:
        process.kill()
        process.wait(timeout=5)
    assert worker.claim(runtime) is None
    expire(database, submission_id)
    with DatabaseInstance(database[0]) as restarted:
        assert worker.process_one(restarted)
    with runtime.session() as db:
        assert db.get(Submission, submission_id).score == 100
        assert db.get(GradingJob, submission_id).attempts == 2


def test_outage_retries_and_exhausted_lease(api, people, prepared, runtime, database, monkeypatch):
    first = UUID(created(api, people, prepared)["id"])

    def fail(*args):
        raise runner.unavailable()

    monkeypatch.setattr(runner, "execute_case", fail)
    for attempt in range(1, 4):
        assert worker.process_one(runtime)
        with runtime.session() as db:
            assert db.get(GradingJob, first).attempts == attempt
            assert db.get(Submission, first).status == ("queued" if attempt < 3 else "failed")
            assert db.scalars(select(StoredCase)).all() == []
        if attempt < 3:
            assert not worker.process_one(runtime)
            with database[1].begin() as conn:
                conn.execute(text("UPDATE grading_jobs SET available_at = clock_timestamp() WHERE submission_id = :id"),
                             {"id": first})
    second = UUID(created(api, people, prepared)["id"])
    for _ in range(3):
        assert worker.claim(runtime).submission_id == second
        expire(database, second)
    assert worker.claim(runtime) is None
    public = must(api.get(f"{ROOT}/{second}/results", headers=people["Student"]["headers"]), 200)
    assert public["failure_code"] == "grading_unavailable" and public["cases"] == []


@pytest.mark.parametrize("verdict", ["compile_error", "runtime_error", "timeout"])
def test_programming_failure_completes(api, people, prepared, runtime, monkeypatch, verdict):
    accepted = created(api, people, prepared)
    monkeypatch.setattr(runner, "execute_case", lambda lang, source, case, timeout:
                        runner.Execution(case.position, verdict, "", ""))
    assert worker.process_one(runtime)
    result = must(api.get(f"{ROOT}/{accepted['id']}", headers=people["Student"]["headers"]), 200)
    assert result["status"] == "completed" and result["verdict"] == verdict
    assert result["score"] == 0 and result["failed_tests"] == 2 and result["failure_code"] is None


def test_queue_and_rate_limits(api, people, prepared, runtime, monkeypatch):
    student, payload = people["Student"], prepared[3]
    monkeypatch.setattr(service, "QUEUE_CAPACITY", 1)
    created(api, people, prepared)
    assert must(submit(api, student, payload), 429)["error"]["code"] == "grading_queue_full"
    monkeypatch.setattr(service, "QUEUE_CAPACITY", 100)
    created(api, people, prepared)
    created(api, people, prepared)
    assert must(submit(api, student, payload), 429)["error"]["code"] == "submission_limit"
    work = worker.claim(runtime)
    assert worker.finish(runtime, work, success(work))
    monkeypatch.setattr(service, "RATE_LIMIT", 3)
    assert must(submit(api, student, payload), 429)["error"]["code"] == "submission_limit"


def test_slow_grading_releases_transactions_and_api(api, people, prepared, runtime, monkeypatch):
    accepted = created(api, people, prepared)
    entered, resume = Event(), Event()

    def slow(work):
        entered.set()
        assert resume.wait(timeout=5)
        return success(work)

    monkeypatch.setattr(worker, "grade", slow)
    with ThreadPoolExecutor(max_workers=2) as pool:
        grading = pool.submit(worker.process_one, runtime)
        try:
            assert entered.wait(5)
            assert not runtime.engine.pool.checkedout()
            response = pool.submit(api.get, f"{ROOT}/{accepted['id']}", headers=people["Student"]["headers"])
            assert must(response.result(timeout=2), 200)["status"] == "running"
            must(api.get("/api/v1/health"), 200)
        finally:
            resume.set()
        assert grading.result(timeout=5)


def test_migration_and_runtime_permissions(api, people, prepared, database, alembic_config):
    created(api, people, prepared)
    command.downgrade(alembic_config, "0005")
    with database[1].connect() as conn:
        assert conn.scalar(text("SELECT to_regclass('public.grading_jobs')")) is None
        assert conn.scalar(text("SELECT count(*) FROM assignments")) == 1
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)
    cli.configure_local_runtime(database[0])
    with database[1].connect() as conn:
        role = {"role": database[0].postgres_runtime_user}
        assert not conn.scalar(text("SELECT has_table_privilege(:role, 'submissions', 'DELETE')"), role)
        assert not conn.scalar(text("SELECT has_table_privilege(:role, 'submission_test_results', 'UPDATE')"), role)
    must(api.get("/api/v1/ready"), 200)


def test_real_http_piston_and_worker_process(people, database):
    settings = database[0]
    env = worker_env(settings)
    server = uvicorn.Server(uvicorn.Config(create_app(settings), log_level="warning", access_log=False))
    with socket() as listener:
        listener.bind(("127.0.0.1", 0))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        process = Popen([sys.executable, "-B", "-m", "codementorai.submissions.worker"], env=env)
        try:
            deadline = monotonic() + 8
            while not server.started and monotonic() < deadline:
                sleep(0.02)
            assert server.started
            with httpx.Client(base_url=f"http://127.0.0.1:{listener.getsockname()[1]}", timeout=20) as client:
                for language in ("python", "c"):
                    _, _, _, payload = publish(client, people, language)
                    data = must(submit(client, people["Student"], payload), 202)
                    assert data["status"] == "queued"
                    deadline = monotonic() + 15
                    while monotonic() < deadline:
                        assert process.poll() is None
                        result = client.get(f"{ROOT}/{data['id']}/results", headers=people["Student"]["headers"])
                        if must(result, 200)["status"] in {"completed", "failed"}:
                            break
                        sleep(0.1)
                    assert result.json()["score"] == 100
                    assert HIDDEN["input"] not in result.text
        finally:
            process.terminate()
            try:
                assert process.wait(timeout=15) == 0
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                server.should_exit = True
                thread.join(timeout=5)
                assert not thread.is_alive()

def test_staff_listing_filters_preserve_scope(api, people, prepared):
    item = created(api, people, prepared)
    params = {"classroom_id": prepared[0]["id"]}
    assert [s["id"] for s in must(api.get(ROOT, headers=people["Teacher"]["headers"], params=params), 200)] == [item["id"]]
    assert must(api.get(ROOT, headers=people["Other"]["headers"], params=params), 200) == []
    assert must(api.get(ROOT, headers=people["Admin"]["headers"], params={"classroom_id": str(uuid4())}), 200) == []
    path = "/api/v1/admin/users"
    found = must(api.get(path, headers=people["Admin"]["headers"], params={"q": "TEACHER"}), 200)
    assert any(row["id"] == people["Teacher"]["id"] for row in found)
    assert all("teacher" in (row["full_name"] + row["email"]).lower() for row in found)
    assert must(api.get(path, headers=people["Admin"]["headers"], params={"q": "%"}), 200) == []
    must(api.get(path, headers=people["Admin"]["headers"], params={"q": "bad\x00search"}), 422)
    must(api.get(path, headers=people["Teacher"]["headers"], params={"q": "Student"}), 403)


def test_submitted_source_has_existing_submission_scope(api, people, prepared):
    classroom, _, _, payload = prepared
    source = payload["source_code"] + "\n# <script>source is text</script>"
    item = must(submit(api, people["Student"], payload | {"source_code": source}), 202)
    url = f"{ROOT}/{item['id']}/source"
    assert "source_code" not in must(api.get(ROOT + "/" + item["id"], headers=people["Student"]["headers"]), 200)
    for role in ("Student", "Teacher", "Admin"):
        result = api.get(url, headers=people[role]["headers"])
        assert result.headers["cache-control"] == "no-store"
        assert must(result, 200) == {"language": "python", "source_code": source}
    for role in ("Second", "Other"):
        must(api.get(url, headers=people[role]["headers"]), 404)
    must(api.get(url), 401)
    must(api.delete(class_path(classroom) + "/members/" + people["Student"]["id"],
                    headers=people["Teacher"]["headers"]), 204)
    must(api.get(url, headers=people["Student"]["headers"]), 404)
    must(api.get(url, headers=people["Teacher"]["headers"]), 200)


def test_bounded_parallel_mixed_language_grading(api, people, runtime, monkeypatch, record_property):
    original_runner = runner.execute
    monkeypatch.setattr(runner, "execute", passing)
    python_room, _, _, python_payload = publish(api, people, "python")
    c_room, _, _, c_payload = publish(api, people, "c")
    must(enrol(api, people["Teacher"], python_room, people["Second"]), 201)
    must(enrol(api, people["Teacher"], c_room, people["Second"]), 201)
    monkeypatch.setattr(runner, "execute", original_runner)
    requests = [(student, payload) for student in ("Student", "Second") for payload in (python_payload, c_payload)]
    start = monotonic()
    with ThreadPoolExecutor(max_workers=2) as pool:
        accepted = list(pool.map(lambda pair: must(submit(api, people[pair[0]], pair[1]), 202), requests))
        assert len({item["id"] for item in accepted}) == 4
        assert list(pool.map(lambda _: worker.process_one(runtime), range(4))) == [True] * 4
    elapsed = monotonic() - start
    record_property("parallel_fixture_seconds", round(elapsed, 3))
    print(f"Mixed workload: 4 submissions, 2 worker threads, {elapsed:.2f}s")
    for item in accepted:
        record = must(api.get(f"{ROOT}/{item['id']}", headers=people["Teacher"]["headers"]), 200)
        assert record["status"] == "completed" and record["score"] == 100
    assert worker.claim(runtime) is None


def test_live_database_outage_and_recovery_isolated(database):
    import psycopg
    from psycopg import sql

    settings, _ = database
    assert settings.postgres_db.startswith("codementor_test_")
    database_name = sql.Identifier(settings.postgres_db)
    server = uvicorn.Server(uvicorn.Config(create_app(settings), log_level="warning", access_log=False))
    with socket() as listener, psycopg.connect(
        host=settings.postgres_host, port=settings.postgres_port, dbname="postgres",
        user=settings.postgres_user, password=settings.postgres_password.get_secret_value(), autocommit=True,
    ) as controller:
        listener.bind(("127.0.0.1", 0))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 8
            while not server.started and monotonic() < deadline:
                sleep(0.02)
            assert server.started
            with httpx.Client(base_url=f"http://127.0.0.1:{listener.getsockname()[1]}", timeout=6) as client:
                must(client.get("/api/v1/ready"), 200)
                controller.execute(sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS false").format(database_name))
                try:
                    controller.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=%s",
                                       (settings.postgres_db,))
                    must(client.get("/api/v1/health"), 200)
                    outage = must(client.get("/api/v1/ready"), 503)
                    assert outage["error"]["code"] == "database_unavailable"
                finally:
                    controller.execute(sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS true").format(database_name))
                must(client.get("/api/v1/ready"), 200)
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            assert not thread.is_alive()
