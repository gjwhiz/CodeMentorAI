from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from secrets import token_urlsafe
from uuid import UUID

import pytest
from alembic import command
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from codementorai import cli
from codementorai.auth.accounts import create_user
from codementorai.auth.models import AuditEvent, Role, User, utc_now
from codementorai.auth.schemas import CreateUser
from codementorai.auth.security import token_hash
from codementorai.classrooms.models import Classroom, ClassroomJoinCode, ClassroomMembership
from codementorai.db.session import Database


BASE = "/api/v1/classrooms"
USERS = "/api/v1/admin/users"
BROWSER = {"Origin": "http://127.0.0.1:8000", "X-CSRF-Protection": "1"}
PASSWORD = token_urlsafe(24)
CLASSROOM = {"name": "Algorithms", "subject": "Computer Science", "semester": "Autumn", "academic_year": 2026}


@pytest.fixture
def people(api, database):
    runtime = Database(database[0])
    created = {}
    actor_id = None
    try:
        with runtime.session.begin() as db:
            for name, role in (
                ("Admin", Role.ADMIN), ("Teacher", Role.TEACHER), ("Other", Role.TEACHER),
                ("Student", Role.STUDENT), ("Second", Role.STUDENT),
            ):
                email = f"{name.lower()}@example.com"
                user = create_user(db, CreateUser(
                    full_name=name, email=email, role=role, temporary_password=PASSWORD,
                ), actor_id=actor_id)
                user.must_change_password = False
                if actor_id is None:
                    actor_id = user.id
                created[name] = {"id": str(user.id), "email": email}
    finally:
        runtime.close()
    for person in created.values():
        response = api.post("/api/v1/auth/login", headers=BROWSER, json={
            "email": person["email"], "password": PASSWORD,
        })
        assert response.status_code == 200
        person["headers"] = {"Authorization": "Bearer " + response.json()["access_token"]}
    return created


def make_classroom(api, person, **fields):
    response = api.post(BASE, headers=person["headers"], json={**CLASSROOM, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def class_path(classroom):
    return f"{BASE}/{classroom['id']}"


def enrol(api, manager, classroom, student):
    return api.post(class_path(classroom) + "/members", headers=manager["headers"],
                    json={"student_id": student["id"]})


def code_for(api, manager, classroom, **fields):
    response = api.post(class_path(classroom) + "/join-code", headers=manager["headers"], json=fields)
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    return response.json()["code"]


def join(api, student, code):
    return api.post(BASE + "/join", headers=student["headers"], json={"code": code})


def patch_user(api, admin, target, **fields):
    return api.patch(f"{USERS}/{target['id']}", headers=admin["headers"], json=fields)


def archive(api, manager, classroom):
    return api.post(class_path(classroom) + "/archive", headers=manager["headers"])


def test_teacher_creates_and_updates_own_classroom(api, people):
    teacher = people["Teacher"]
    classroom = make_classroom(api, teacher, description="First cohort")
    assert classroom["teacher_id"] == teacher["id"]
    assert classroom["semester"] == "Autumn" and classroom["academic_year"] == 2026
    assert classroom["archived_at"] is None
    update = api.patch(class_path(classroom), headers=teacher["headers"], json={
        "name": "Data Structures", "description": None,
    })
    assert update.status_code == 200
    assert update.json()["name"] == "Data Structures" and update.json()["description"] is None
    assert update.json()["updated_at"] > classroom["updated_at"]
    assert api.post(BASE, headers=teacher["headers"], json={
        **CLASSROOM, "teacher_id": people["Other"]["id"],
    }).status_code == 403
    assert api.patch(class_path(classroom), headers=teacher["headers"], json={
        "teacher_id": people["Other"]["id"],
    }).status_code == 422


def test_admin_creates_on_behalf_and_oversees_classrooms(api, people):
    admin, teacher, other = (people[name] for name in ("Admin", "Teacher", "Other"))
    first = make_classroom(api, admin, teacher_id=teacher["id"])
    second = make_classroom(api, other, name="Databases")
    assert first["teacher_id"] == teacher["id"]
    assert api.get(class_path(first), headers=teacher["headers"]).status_code == 200
    listed = api.get(BASE, headers=admin["headers"]).json()
    assert {item["id"] for item in listed} == {first["id"], second["id"]}
    assert api.patch(class_path(second), headers=admin["headers"], json={
        "description": "Reviewed",
    }).status_code == 200
    assert api.post(BASE, headers=admin["headers"], json=CLASSROOM).status_code == 422
    assert api.post(BASE, headers=admin["headers"], json={
        **CLASSROOM, "teacher_id": people["Student"]["id"],
    }).status_code == 422


def test_teacher_direct_object_reference_isolation(api, people):
    classroom = make_classroom(api, people["Teacher"])
    headers = people["Other"]["headers"]
    path = class_path(classroom)
    assert api.get(BASE, headers=headers).json() == []
    for method, suffix, body in (
        ("GET", "", None), ("PATCH", "", {"name": "Unauthorized"}),
        ("POST", "/archive", None), ("GET", "/members", None),
        ("POST", "/members", {"student_id": people["Student"]["id"]}),
        ("DELETE", "/members/" + people["Student"]["id"], None),
        ("POST", "/join-code", None), ("DELETE", "/join-code", None),
    ):
        response = api.request(method, path + suffix, headers=headers, json=body)
        assert response.status_code == 404, (method, suffix, response.status_code)


def test_student_access_requires_membership_and_excludes_management(api, people):
    teacher, student = people["Teacher"], people["Student"]
    classroom = make_classroom(api, teacher)
    other = make_classroom(api, teacher, name="Networking")
    headers = student["headers"]
    path = class_path(classroom)
    assert api.post(BASE, headers=headers, json=CLASSROOM).status_code == 403
    assert api.get(BASE, headers=headers).json() == []
    assert api.get(path, headers=headers).status_code == 404
    assert enrol(api, teacher, classroom, student).status_code == 201
    assert api.get(path, headers=headers).status_code == 200
    assert api.get(class_path(other), headers=headers).status_code == 404
    assert [item["id"] for item in api.get(BASE, headers=headers).json()] == [classroom["id"]]
    for method, suffix, body in (
        ("PATCH", "", {"name": "Unauthorized"}), ("POST", "/archive", None),
        ("GET", "/members", None), ("POST", "/members", {"student_id": student["id"]}),
        ("DELETE", "/members/" + student["id"], None),
        ("POST", "/join-code", None), ("DELETE", "/join-code", None),
    ):
        response = api.request(method, path + suffix, headers=headers, json=body)
        assert response.status_code == 403, (method, suffix)


def test_manual_enrolment_removal_and_reenrolment_history(api, people):
    teacher, student = people["Teacher"], people["Student"]
    classroom = make_classroom(api, teacher)
    first = enrol(api, teacher, classroom, student)
    assert first.status_code == 201 and first.json()["enrolled_by_id"] == teacher["id"]
    assert enrol(api, teacher, classroom, student).json()["error"]["code"] == "already_enrolled"
    members_path = class_path(classroom) + "/members"
    assert api.delete(f"{members_path}/{student['id']}", headers=teacher["headers"]).status_code == 204
    assert api.get(class_path(classroom), headers=student["headers"]).status_code == 404
    assert api.get(BASE, headers=student["headers"]).json() == []
    assert api.get(members_path, headers=teacher["headers"]).json() == []
    second = enrol(api, teacher, classroom, student)
    assert second.status_code == 201 and second.json()["id"] != first.json()["id"]
    rows = api.get(members_path, headers=teacher["headers"], params={"include_removed": True}).json()
    assert len(rows) == 2
    removed = next(row for row in rows if row["id"] == first.json()["id"])
    assert removed["removed_at"] and removed["removed_by_id"] == teacher["id"]


@pytest.mark.parametrize("target", ["Admin", "Other", "Second"])
def test_manual_enrolment_rejects_inactive_and_nonstudent_accounts(api, people, target):
    teacher, admin, candidate = people["Teacher"], people["Admin"], people[target]
    classroom = make_classroom(api, teacher)
    if target == "Second":
        assert patch_user(api, admin, candidate, is_active=False).status_code == 200
    response = enrol(api, teacher, classroom, candidate)
    assert response.status_code == 422 and response.json()["error"]["code"] == "student_unavailable"


def test_join_by_code_and_confidentiality(api, people, database, capsys):
    teacher, student = people["Teacher"], people["Student"]
    classroom = make_classroom(api, teacher)
    code = code_for(api, teacher, classroom, expires_in_hours=2)
    assert len(code) == 20
    assert join(api, teacher, code).status_code == 403
    response = join(api, student, " " + code.lower() + " ")
    assert response.status_code == 200 and response.json() == classroom
    assert join(api, student, code).status_code == 200
    for request in (
        api.get(BASE, headers=teacher["headers"]),
        api.get(class_path(classroom), headers=student["headers"]),
        api.get(class_path(classroom) + "/members", headers=teacher["headers"]),
    ):
        assert code not in request.text and token_hash(code) not in request.text
    with Session(database[1]) as db:
        row = db.get(ClassroomJoinCode, token_hash(code))
        assert row is not None and row.code_hash != code
        assert row.expires_at - row.created_at == timedelta(hours=2)
        events = db.scalars(select(AuditEvent).where(AuditEvent.classroom_id == UUID(classroom["id"]))).all()
        assert {event.action for event in events} == {
            "classroom_created", "classroom_code_generated", "classroom_joined",
        }
        assert len(events) == 3 and code not in "".join(event.action for event in events)
    output = capsys.readouterr()
    assert code not in output.out + output.err


def test_pre_removal_code_cannot_restore_access(api, people):
    teacher, student, second = (people[name] for name in ("Teacher", "Student", "Second"))
    classroom = make_classroom(api, teacher)
    old_code = code_for(api, teacher, classroom)
    assert join(api, student, old_code).status_code == 200
    assert api.delete(
        class_path(classroom) + f"/members/{student['id']}", headers=teacher["headers"],
    ).status_code == 204
    assert join(api, student, old_code).status_code == 404
    assert api.get(class_path(classroom), headers=student["headers"]).status_code == 404
    assert join(api, second, old_code).status_code == 200
    assert join(api, student, code_for(api, teacher, classroom)).status_code == 200


def test_expired_invalid_revoked_and_replaced_codes(api, people, database):
    teacher, student = people["Teacher"], people["Student"]
    classroom = make_classroom(api, teacher)
    expired = code_for(api, teacher, classroom)
    with Session(database[1]) as db, db.begin():
        record = db.get(ClassroomJoinCode, token_hash(expired))
        record.created_at = utc_now() - timedelta(hours=2)
        record.expires_at = utc_now() - timedelta(hours=1)
    # Exercise expiry before regeneration can revoke the expired record.
    assert join(api, student, expired).status_code == 404
    with Session(database[1]) as db:
        assert db.get(ClassroomJoinCode, token_hash(expired)).revoked_at is None
    first = code_for(api, teacher, classroom)
    replacement = code_for(api, teacher, classroom)
    path = class_path(classroom) + "/join-code"
    assert first != replacement
    assert api.delete(path, headers=teacher["headers"]).status_code == 204
    assert api.delete(path, headers=teacher["headers"]).status_code == 204
    outcomes = [join(api, student, value) for value in ("!", expired, first, replacement)]
    assert all(outcome.status_code == 404 for outcome in outcomes)
    assert all(outcome.json() == outcomes[0].json() for outcome in outcomes)
    with Session(database[1]) as db:
        assert all(db.get(ClassroomJoinCode, token_hash(code)).revoked_at
                   for code in (expired, first, replacement))


def test_join_attempts_are_rate_limited(api, people):
    for _ in range(10):
        assert join(api, people["Student"], "!").status_code == 404
    throttled = join(api, people["Student"], "!")
    assert throttled.status_code == 429 and throttled.headers["retry-after"] == "300"
    assert join(api, people["Second"], "!").status_code == 404


def test_concurrent_manual_enrolment_and_database_uniqueness(api, people, database):
    teacher, student = people["Teacher"], people["Student"]
    classroom = make_classroom(api, teacher)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: enrol(api, teacher, classroom, student).status_code, range(2)))
    assert sorted(results) == [201, 409]
    with Session(database[1]) as db:
        assert db.scalar(select(func.count()).select_from(ClassroomMembership)) == 1
        db.add(ClassroomMembership(
            classroom_id=UUID(classroom["id"]), student_id=UUID(student["id"]),
            enrolled_by_id=UUID(teacher["id"]),
        ))
        with pytest.raises(IntegrityError) as failure:
            db.commit()
        assert failure.value.orig.sqlstate == "23505"
        assert failure.value.orig.diag.constraint_name == "uq_classroom_memberships_active"


def test_concurrent_code_enrolment_is_idempotent(api, people, database):
    teacher, student = people["Teacher"], people["Student"]
    classroom = make_classroom(api, teacher)
    code = code_for(api, teacher, classroom)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: join(api, student, code).status_code, range(2)))
    assert results == [200, 200]
    with Session(database[1]) as db:
        assert db.scalar(select(func.count()).select_from(ClassroomMembership)) == 1


def test_archive_revokes_codes_and_keeps_membership_history(api, people, database):
    teacher, student, second = (people[name] for name in ("Teacher", "Student", "Second"))
    classroom = make_classroom(api, teacher)
    assert enrol(api, teacher, classroom, student).status_code == 201
    code = code_for(api, teacher, classroom)
    archived = archive(api, teacher, classroom).json()
    assert archived["archived_at"]
    assert archive(api, teacher, classroom).json()["archived_at"] == archived["archived_at"]
    assert api.get(class_path(classroom), headers=student["headers"]).status_code == 200
    assert api.get(BASE, headers=student["headers"], params={"archived": False}).json() == []
    assert len(api.get(BASE, headers=student["headers"], params={"archived": True}).json()) == 1
    assert enrol(api, teacher, classroom, second).json()["error"]["code"] == "classroom_archived"
    assert join(api, second, code).status_code == 404
    assert api.post(class_path(classroom) + "/join-code", headers=teacher["headers"]).status_code == 409
    with Session(database[1]) as db:
        assert db.get(ClassroomJoinCode, token_hash(code)).revoked_at is not None


def test_classroom_and_member_search_pagination(api, people):
    teacher = people["Teacher"]
    first = make_classroom(api, teacher, name="Networks 100%")
    make_classroom(api, teacher, name="Networks Advanced", subject="Security")
    make_classroom(api, people["Other"], name="Networks 100%")
    headers = teacher["headers"]
    page1 = api.get(BASE, headers=headers, params={"q": "network", "limit": 1}).json()
    page2 = api.get(BASE, headers=headers, params={"q": "NETWORK", "limit": 1, "offset": 1}).json()
    assert len(page1) == len(page2) == 1 and page1[0]["id"] != page2[0]["id"]
    assert [row["id"] for row in api.get(BASE, headers=headers, params={"q": "%"}).json()] == [first["id"]]
    assert len(api.get(BASE, headers=headers, params={"q": "security"}).json()) == 1
    for name in ("Student", "Second"):
        assert enrol(api, teacher, first, people[name]).status_code == 201
    path = class_path(first) + "/members"
    page1 = api.get(path, headers=headers, params={"q": "@example.com", "limit": 1}).json()
    page2 = api.get(path, headers=headers, params={"q": "@example.com", "limit": 1, "offset": 1}).json()
    assert len(page1) == len(page2) == 1 and page1[0]["id"] != page2[0]["id"]
    assert [row["student_id"] for row in api.get(path, headers=headers, params={"q": "STUDENT"}).json()] == [
        people["Student"]["id"],
    ]
    assert api.get(BASE, headers=headers, params={"limit": 101}).status_code == 422


def test_owner_deactivation_and_role_change_preserve_history(api, people, database):
    admin, teacher, student, second = (people[name] for name in ("Admin", "Teacher", "Student", "Second"))
    classroom = make_classroom(api, teacher)
    assert enrol(api, teacher, classroom, student).status_code == 201
    code = code_for(api, teacher, classroom)
    assert patch_user(api, admin, teacher, role="student").json()["error"]["code"] == "teacher_owns_classrooms"
    assert patch_user(api, admin, teacher, is_active=False).status_code == 200
    assert api.get(class_path(classroom), headers=teacher["headers"]).status_code == 401
    assert api.get(class_path(classroom), headers=student["headers"]).status_code == 200
    assert join(api, second, code).status_code == 404
    assert enrol(api, admin, classroom, second).json()["error"]["code"] == "classroom_owner_inactive"
    assert patch_user(api, admin, teacher, role="student").status_code == 409
    assert archive(api, admin, classroom).status_code == 200
    assert patch_user(api, admin, teacher, role="student").status_code == 200
    with Session(database[1]) as db:
        assert db.get(Classroom, UUID(classroom["id"])).teacher_id == UUID(teacher["id"])
        assert db.get(ClassroomJoinCode, token_hash(code)).revoked_at is not None


def test_student_account_changes_preserve_history_and_block_role_change(api, people):
    admin, teacher, student = (people[name] for name in ("Admin", "Teacher", "Student"))
    classroom = make_classroom(api, teacher)
    assert enrol(api, teacher, classroom, student).status_code == 201
    assert patch_user(api, admin, student, is_active=False).status_code == 200
    assert api.get(class_path(classroom), headers=student["headers"]).status_code == 401
    path = class_path(classroom) + "/members"
    roster = api.get(path, headers=teacher["headers"]).json()
    assert len(roster) == 1 and not roster[0]["student_is_active"] and roster[0]["removed_at"] is None
    assert archive(api, admin, classroom).status_code == 200
    assert patch_user(api, admin, student, role="teacher").json()["error"]["code"] == "student_has_memberships"
    assert api.delete(f"{path}/{student['id']}", headers=admin["headers"]).status_code == 204
    assert patch_user(api, admin, student, role="teacher").status_code == 200
    history = api.get(path, headers=admin["headers"], params={"include_removed": True}).json()
    assert history[0]["student_id"] == student["id"] and history[0]["removed_at"]


def test_role_change_races_with_classroom_creation(api, people):
    admin, teacher = people["Admin"], people["Teacher"]

    def create():
        return api.post(BASE, headers=teacher["headers"], json=CLASSROOM).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        creation = pool.submit(create)
        role_change = pool.submit(patch_user, api, admin, teacher, role="student")
        statuses = creation.result(), role_change.result().status_code
    assert statuses in {(201, 409), (401, 200)}


def test_classroom_migration_round_trip_preserves_identity(api, people, database, alembic_config):
    settings, engine = database
    classroom = make_classroom(api, people["Teacher"])
    command.downgrade(alembic_config, "0002")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0002"
        assert connection.scalar(text("SELECT to_regclass('public.classrooms')")) is None
        assert connection.scalar(text("SELECT count(*) FROM users WHERE id = :id"),
                                 {"id": UUID(people["Teacher"]["id"])}) == 1
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)
    cli.configure_local_runtime(settings)
    assert api.get(class_path(classroom), headers=people["Teacher"]["headers"]).status_code == 404


def test_invalid_text_and_offsets_are_422(api, people):
    teacher = people["Teacher"]
    classroom = make_classroom(api, teacher)
    for field, value in (("name", "Bad\x00name"), ("subject", "Bad\x07subject")):
        assert api.patch(class_path(classroom), headers=teacher["headers"], json={field: value}).status_code == 422
    assert api.patch(class_path(classroom), headers=teacher["headers"],
                     json={"description": "line one\nline two"}).status_code == 200
    for url, headers in (
        (BASE, teacher["headers"]), (class_path(classroom) + "/members", teacher["headers"]),
        (USERS, people["Admin"]["headers"]),
    ):
        assert api.get(url, headers=headers, params={"offset": 2**63}).status_code == 422
    assert api.get(BASE, headers=teacher["headers"], params={"q": "x\x00y"}).status_code == 422
    assert patch_user(api, people["Admin"], teacher, full_name="Bad\x00name").status_code == 422
    assert api.post("/api/v1/auth/login", headers=BROWSER, json={
        "email": people["Admin"]["email"], "password": PASSWORD + "\x00",
    }).status_code == 422


def test_removal_order_ignores_skewed_code_timestamps(api, people, database):
    teacher, student = people["Teacher"], people["Student"]
    classroom = make_classroom(api, teacher)
    old_code = code_for(api, teacher, classroom)
    assert join(api, student, old_code).status_code == 200
    # Simulate an issuer clock ahead of the removal clock in disposable data.
    with Session(database[1]) as db, db.begin():
        code = db.get(ClassroomJoinCode, token_hash(old_code))
        code.created_at += timedelta(hours=1)
        code.expires_at += timedelta(hours=1)
    assert api.delete(class_path(classroom) + f"/members/{student['id']}",
                      headers=teacher["headers"]).status_code == 204
    assert join(api, student, old_code).status_code == 404
    new_code = code_for(api, teacher, classroom)
    with Session(database[1]) as db, db.begin():
        code = db.get(ClassroomJoinCode, token_hash(new_code))
        code.created_at -= timedelta(hours=1)
        code.expires_at -= timedelta(hours=1)
    assert join(api, student, new_code).status_code == 200


def test_ordering_migration_backfills_members_and_revokes_old_codes(api, people, database, alembic_config):
    teacher, student = people["Teacher"], people["Student"]
    classroom = make_classroom(api, teacher)
    code = code_for(api, teacher, classroom)
    assert join(api, student, code).status_code == 200
    assert api.delete(class_path(classroom) + f"/members/{student['id']}",
                      headers=teacher["headers"]).status_code == 204
    command.downgrade(alembic_config, "0003")
    command.upgrade(alembic_config, "head")
    cli.configure_local_runtime(database[0])
    command.check(alembic_config)
    with Session(database[1]) as db:
        member = db.scalar(select(ClassroomMembership).where(
            ClassroomMembership.classroom_id == UUID(classroom["id"]),
        ))
        assert member.removed_at is not None and member.removed_order == 0
        assert db.get(ClassroomJoinCode, token_hash(code)).revoked_at is not None
    assert join(api, student, code).status_code == 404
    assert join(api, student, code_for(api, teacher, classroom)).status_code == 200


@pytest.mark.parametrize("operation", ["create", "reset"])
def test_admin_password_hashing_does_not_block_classroom_writes(api, people, monkeypatch, operation):
    from threading import Event

    from codementorai.api.v1 import admin as admin_routes

    ready, released = Event(), Event()
    original = admin_routes.hash_password

    def paused(value):
        ready.set()
        assert released.wait(timeout=5)
        return original(value)

    monkeypatch.setattr(admin_routes, "hash_password", paused)
    admin, teacher, student = people["Admin"], people["Teacher"], people["Student"]

    def write():
        if operation == "create":
            return api.post(USERS, headers=admin["headers"], json={
                "full_name": "Contention test", "email": "contention@example.com",
                "role": "student", "temporary_password": token_urlsafe(24),
            })
        return api.post(f"{USERS}/{student['id']}/reset-password", headers=admin["headers"],
                        json={"temporary_password": token_urlsafe(24)})

    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(write)
        try:
            assert ready.wait(timeout=4)
            classroom = pool.submit(make_classroom, api, teacher, name="Independent classroom")
            assert classroom.result(timeout=3)["name"] == "Independent classroom"
        finally:
            released.set()
        assert pending.result(timeout=4).status_code == (201 if operation == "create" else 204)


def test_admin_session_rechecked_after_password_hashing(api, people, monkeypatch):
    from threading import Event

    from codementorai.api.v1 import admin as admin_routes

    ready, released = Event(), Event()
    original = admin_routes.hash_password
    admin = people["Admin"]

    def paused(value):
        ready.set()
        assert released.wait(timeout=5)
        return original(value)

    monkeypatch.setattr(admin_routes, "hash_password", paused)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(api.post, USERS, headers=admin["headers"], json={
            "full_name": "Stale request", "email": "stale@example.com", "role": "student",
            "temporary_password": token_urlsafe(24),
        })
        try:
            assert ready.wait(timeout=4)
            changed = api.post("/api/v1/auth/change-password", headers=admin["headers"], json={
                "current_password": PASSWORD, "new_password": token_urlsafe(24),
            })
            assert changed.status_code == 204
        finally:
            released.set()
        assert pending.result(timeout=4).status_code == 401
