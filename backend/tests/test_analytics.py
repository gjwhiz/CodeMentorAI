import csv
from datetime import timedelta
from io import StringIO
from uuid import UUID, uuid4

import pytest

from codementorai.assignments import runner
from codementorai.auth.models import utc_now
from codementorai.submissions import worker
from codementorai.submissions.models import GradingJob, Submission
from test_assignments import C, PYTHON, configure, must, passing, setup_assignment
from test_classrooms import archive, class_path, enrol, make_classroom, people  # noqa: F401
from test_submissions import runtime, submit  # noqa: F401

ROOT = "/api/v1/analytics"


@pytest.fixture
def academic(api, people, runtime, monkeypatch):
    monkeypatch.setattr(runner, "execute", passing)
    room = make_classroom(api, people["Teacher"])
    teacher = people["Teacher"]["headers"]
    for name in ("Student", "Second"):
        must(enrol(api, people["Teacher"], room, people[name]), 201)

    def assignment(title, language="python", tags=("loops",), **metadata):
        _, path, version = setup_assignment(api, room, teacher, title=title,
                                            language=language, tags=list(tags), **metadata)
        configure(api, version, teacher, PYTHON if language == "python" else C)
        must(api.post(version + "/validate", headers=teacher), 200)
        must(api.post(version + "/publish", headers=teacher), 200)
        return path, version

    def attempt(path, student, outcomes=None, language="python"):
        data = {"classroom_id": room["id"], "assignment_id": path.rsplit("/", 1)[-1],
                "language": language, "source_code": "source-confidential"}
        item = must(submit(api, people[student], data), 202)
        if outcomes:
            job = worker.claim(runtime)
            assert str(job.submission_id) == item["id"]
            assert worker.finish(runtime, job, [
                runner.Execution(case.position, verdict, "stdout-confidential", "stderr-confidential")
                for case, verdict in zip(job.cases, outcomes)
            ])
        return item

    first, version = assignment("=2+3", tags=("loops", "arrays"))
    attempt(first, "Student", ["wrong_answer", "wrong_answer"])
    next_version = must(api.post(version + "/fork", headers=teacher), 201)
    next_path = first + "/versions/" + next_version["version_id"]
    must(api.post(next_path + "/validate", headers=teacher), 200)
    must(api.post(next_path + "/publish", headers=teacher), 200)
    attempt(first, "Student", ["passed", "wrong_answer"])
    attempt(first, "Second", ["passed", "passed"])
    second, _ = assignment("A second exercise", language="c")
    attempt(second, "Student", ["wrong_answer", "wrong_answer"], language="c")
    failed = attempt(second, "Second", language="c")
    with runtime.session.begin() as db:
        row = db.get(Submission, UUID(failed["id"]))
        worker.fail_terminal(row, utc_now())
        db.get(GradingJob, row.id).available_at = None
    attempt(second, "Student", language="c")
    practice, _ = assignment("Loops practice", language="c")
    assignment("Expired practice", deadline=(utc_now() - timedelta(days=1)).isoformat())
    archived, _ = assignment("Archived practice")
    must(api.post(archived + "/archive", headers=teacher), 200)
    setup_assignment(api, room, teacher, title="Private draft")
    return room, first, practice


def test_progress_concepts_recommendations_and_csv(api, people, academic):
    room, first, practice = academic
    student = people["Student"]["headers"]
    res = api.get(ROOT, headers=student)
    data = must(res, 200)
    assert res.headers["cache-control"] == "no-store"
    summary = data["summary"]
    assert (summary["completed_attempts"], summary["attempted_assignments"], summary["solved_assignments"]) == (3, 2, 0)
    assert (summary["first_score"], summary["latest_score"], summary["average_score"]) == (0, 25, 25)
    assert (summary["roster_attempts"], summary["opportunities"]) == (2, 5)
    assert [(r["tag"], r["assignments"], r["score"], r["band"]) for r in data["concepts"]] == [
        ("loops", 2, 25, "needs_practice"), ("arrays", 1, 50, "insufficient"),
    ]
    choices = {a["title"]: a for a in data["practice"]}
    assert set(choices) == {"A second exercise", "Loops practice", "=2+3"}
    assert [a["title"] for a in data["practice"]] == ["A second exercise", "=2+3", "Loops practice"]
    assert choices["Loops practice"]["id"] == practice.rsplit("/", 1)[-1]
    assert choices["Loops practice"]["concept"] == "loops"
    assert {r["language"]: r["attempts"] for r in data["languages"]} == {"c": 1, "python": 2}
    assert data["trend"][0]["score"] == 25
    for secret in ("source-confidential", "stdout-confidential", "19387", "Private draft", "reference_similarity"):
        assert secret not in res.text
    other = must(api.get(ROOT, headers=people["Second"]["headers"]), 200)
    assert other["summary"]["completed_attempts"] == 1 and other["summary"]["solved_assignments"] == 1
    assert "=2+3" not in {item["title"] for item in other["practice"]}

    csv_res = api.get(ROOT + "/reports/history", headers=student)
    assert csv_res.status_code == 200 and csv_res.headers["cache-control"] == "no-store"
    rows = list(csv.DictReader(StringIO(csv_res.text)))
    assert len(rows) == 4 and sum(r["title"] == "'=2+3" for r in rows) == 2
    assert {r["status"] for r in rows} == {"completed", "queued"}
    assert "source-confidential" not in csv_res.text
    assert must(api.get(ROOT, headers=student, params={"language": "c"}), 200)["summary"]["average_score"] == 0
    end = (utc_now().date() - timedelta(days=1)).isoformat()
    assert must(api.get(ROOT, headers=student, params={"end": end}), 200)["summary"]["average_score"] is None
    must(api.get(ROOT, headers=student, params={"start": "2000-01-01"}), 422)
    must(api.get(ROOT, headers=student, params={"student_id": people["Second"]["id"]}), 422)
    must(api.get(ROOT + "/reports/students", headers=student), 403)
    must(api.delete(class_path(room) + "/members/" + people["Student"]["id"], headers=people["Teacher"]["headers"]), 204)
    must(api.get(ROOT, headers=student, params={"classroom_id": room["id"]}), 404)
    must(api.get(ROOT, headers=student, params={"assignment_id": first.rsplit("/", 1)[-1]}), 404)
    assert must(api.get(ROOT, headers=student), 200)["recent"] == []


def test_teacher_and_institution_aggregation(api, people, academic, monkeypatch):
    room, first, _ = academic
    teacher = people["Teacher"]["headers"]
    params = {"classroom_id": room["id"]}
    result = must(api.get(ROOT, headers=teacher, params=params), 200)
    s = result["summary"]
    assert (s["active_students"], s["roster_attempts"], s["roster_solves"], s["opportunities"]) == (2, 3, 1, 10)
    assert s["completed_attempts"] == 4 and s["average_score"] == 50
    assert result["distribution"] == [{"lower": 0, "count": 1}, {"lower": 40, "count": 1}, {"lower": 80, "count": 1}]
    assert result["errors"] == [{"kind": "deterministic", "category": "wrong_answer", "count": 3}]
    assert sorted(row["score"] for row in result["students"]) == [25, 100]
    focus = params | {"assignment_id": first.rsplit("/", 1)[-1], "student_id": people["Second"]["id"]}
    assert must(api.get(ROOT, headers=teacher, params=focus), 200)["summary"]["average_score"] == 100
    must(api.get(ROOT, headers=people["Other"]["headers"], params=params), 404)
    must(api.get(ROOT, headers=teacher, params=params | {"assignment_id": str(uuid4())}), 404)
    must(api.get(ROOT, headers=teacher, params=params | {"limit": 101}), 422)
    from codementorai.api.v1 import analytics
    monkeypatch.setattr(analytics, "EXPORT_LIMIT", 1)
    must(api.get(ROOT + "/reports/students", headers=teacher, params=params), 422)
    admin = people["Admin"]["headers"]
    overview = must(api.get(ROOT, headers=admin), 200)
    assert overview["statuses"] == [{"category": "completed", "count": 4}, {"category": "failed", "count": 1},
                                    {"category": "queued", "count": 1}]
    assert overview["assignments"] == [{"category": "archived", "count": 1}, {"category": "draft", "count": 1},
                                       {"category": "published", "count": 4}]
    assert "full_name" not in str(overview)
    must(api.get(ROOT + "/reports/overview", headers=teacher, params=params), 403)
    must(archive(api, people["Teacher"], room), 200)
    student = must(api.get(ROOT, headers=people["Student"]["headers"], params=params), 200)
    assert student["summary"]["completed_attempts"] == 3 and not student["practice"]
