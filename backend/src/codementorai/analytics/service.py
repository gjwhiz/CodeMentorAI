"""PostgreSQL read models for role-scoped analytics."""
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from codementorai.api.errors import ApiError
from codementorai.auth.models import Role, User

BASE = """
WITH rooms AS (
    SELECT c.id, c.archived_at FROM classrooms c WHERE {rooms}
), roster AS (
    SELECT m.classroom_id, m.student_id, u.full_name FROM classroom_memberships m
    JOIN rooms r ON r.id = m.classroom_id JOIN users u ON u.id = m.student_id
    WHERE m.removed_at IS NULL AND u.is_active AND u.role = 'student'
      AND (CAST(:student AS uuid) IS NULL OR m.student_id = :student)
), assignments_in_scope AS (
    SELECT a.id, a.classroom_id, a.archived_at, r.archived_at AS classroom_archived
    FROM assignments a JOIN rooms r ON r.id = a.classroom_id
    WHERE CAST(:assignment AS uuid) IS NULL OR a.id = :assignment
), published AS (
    SELECT a.*, v.title, v.language, v.difficulty, v.deadline, v.id AS version_id
    FROM assignments_in_scope a
    JOIN LATERAL (
        SELECT id, title, language, difficulty, deadline FROM assignment_versions
        WHERE assignment_id = a.id AND published_at IS NOT NULL ORDER BY number DESC LIMIT 1
    ) v ON TRUE
    WHERE CAST(:language AS text) IS NULL OR v.language = :language
), activity AS (
    SELECT s.id, s.student_id, s.assignment_id, s.version_id, s.language, s.status,
           s.created_at, s.score, s.verdict, v.title
    FROM submissions s JOIN assignments_in_scope a ON a.id = s.assignment_id
    JOIN assignment_versions v ON v.id = s.version_id
    WHERE s.created_at >= :start AND s.created_at < :end
      AND (CAST(:language AS text) IS NULL OR s.language = :language)
      AND (CAST(:student AS uuid) IS NULL OR s.student_id = :student)
), grades AS (
    SELECT * FROM activity WHERE status = 'completed' AND score IS NOT NULL
), pairs AS (
    SELECT student_id, assignment_id, max(score) AS best, bool_or(verdict = 'passed') AS solved,
           (array_agg(score ORDER BY created_at, id))[1] AS first,
           (array_agg(score ORDER BY created_at DESC, id DESC))[1] AS latest
    FROM grades GROUP BY student_id, assignment_id
), tag_pairs AS (
    SELECT c.tag, g.student_id, g.assignment_id, max(g.score) AS best, max(g.created_at) AS recent
    FROM grades g JOIN assignment_concepts c ON c.version_id = g.version_id
    GROUP BY c.tag, g.student_id, g.assignment_id
), concepts AS (
    SELECT tag, count(DISTINCT assignment_id) AS assignments, count(*) AS observations,
           avg(best) AS score, max(recent) AS recent FROM tag_pairs GROUP BY tag
)
"""

SUMMARY = """
SELECT (SELECT count(*) FROM grades) AS completed_attempts,
       (SELECT count(DISTINCT assignment_id) FROM pairs) AS attempted_assignments,
       (SELECT count(DISTINCT assignment_id) FROM pairs WHERE solved) AS solved_assignments,
       (SELECT count(DISTINCT student_id) FROM pairs) AS participating_students,
       (SELECT count(DISTINCT student_id) FROM roster) AS active_students,
       (SELECT count(*) FROM published) AS published_assignments,
       (SELECT count(*) FROM pairs) AS attempted_pairs,
       (SELECT count(*) FROM pairs WHERE solved) AS solved_pairs,
       (SELECT avg(first) FROM pairs) AS first_score,
       (SELECT avg(latest) FROM pairs) AS latest_score,
       (SELECT avg(best) FROM pairs) AS average_score,
       (SELECT count(*) FROM pairs p JOIN published a ON a.id = p.assignment_id
        JOIN roster r ON r.classroom_id = a.classroom_id AND r.student_id = p.student_id) AS roster_attempts,
       (SELECT count(*) FROM pairs p JOIN published a ON a.id = p.assignment_id
        JOIN roster r ON r.classroom_id = a.classroom_id AND r.student_id = p.student_id
        WHERE p.solved) AS roster_solves,
       (SELECT count(*) FROM published a JOIN roster r ON r.classroom_id = a.classroom_id) AS opportunities
"""
CONCEPTS = """
SELECT *, CASE WHEN assignments < 2 THEN 'insufficient' WHEN score < 60 THEN 'needs_practice'
               WHEN score < 80 THEN 'developing' ELSE 'strong_observed' END AS band
FROM concepts ORDER BY score, tag LIMIT :limit OFFSET :offset
"""
HISTORY = """
SELECT id, title, assignment_id, version_id, language, status, created_at, score, verdict
FROM activity ORDER BY created_at DESC, id DESC LIMIT :limit OFFSET :offset
"""
STUDENTS = """
SELECT r.student_id, r.full_name, count(p.assignment_id) AS attempted,
       count(*) FILTER (WHERE p.solved) AS solved, avg(p.best) AS score
FROM roster r LEFT JOIN pairs p ON p.student_id = r.student_id
GROUP BY r.student_id, r.full_name ORDER BY r.full_name, r.student_id LIMIT :limit OFFSET :offset
"""
ASSIGNMENTS = """
SELECT a.id, a.title, a.difficulty, a.language, count(p.student_id) AS participating,
       count(*) FILTER (WHERE p.solved) AS solved, avg(p.best) AS score,
       (SELECT count(*) FROM roster r WHERE r.classroom_id = a.classroom_id) AS active_students,
       count(p.student_id) FILTER (WHERE r.student_id IS NOT NULL) AS roster_participating,
       count(p.student_id) FILTER (WHERE r.student_id IS NOT NULL AND p.solved) AS roster_solved
FROM published a LEFT JOIN pairs p ON p.assignment_id = a.id
LEFT JOIN roster r ON r.classroom_id = a.classroom_id AND r.student_id = p.student_id
GROUP BY a.id, a.title, a.difficulty, a.language, a.classroom_id
ORDER BY a.title, a.id LIMIT :limit OFFSET :offset
"""
PRACTICE = """
SELECT a.id, a.classroom_id, a.title, a.language, a.difficulty, a.deadline, gap.tag AS concept,
       p.best AS previous_score
FROM published a LEFT JOIN pairs p ON p.assignment_id = a.id
LEFT JOIN LATERAL (
    SELECT c.tag FROM assignment_concepts ac JOIN concepts c ON c.tag = ac.tag
    WHERE ac.version_id = a.version_id AND c.assignments >= 2 AND c.score < 60
    ORDER BY c.score, c.tag LIMIT 1
) gap ON TRUE
WHERE a.archived_at IS NULL AND a.classroom_archived IS NULL
      AND (a.deadline IS NULL OR a.deadline > now())
      AND NOT EXISTS (
          SELECT 1 FROM submissions solved WHERE solved.student_id = :student
          AND solved.assignment_id = a.id AND solved.status = 'completed' AND solved.verdict = 'passed'
      )
ORDER BY (gap.tag IS NULL), (a.difficulty <> 'beginner'), p.best NULLS LAST, a.title, a.id
LIMIT 8
"""
ERRORS = """
SELECT 'deterministic' AS kind, verdict AS category, count(*) AS count FROM grades
WHERE verdict <> 'passed' GROUP BY verdict
UNION ALL
SELECT CASE WHEN d.advisory THEN 'advisory_ml' ELSE 'fallback' END,
       CASE WHEN d.advisory THEN d.category ELSE 'unknown' END, count(*)
FROM grades g JOIN submission_diagnoses d ON d.submission_id = g.id
WHERE g.verdict = 'wrong_answer' AND (d.advisory OR d.status = 'fallback')
GROUP BY 1, 2 ORDER BY 1, 2
"""
TREND = """
SELECT week, avg(best) AS score, count(*) AS observations FROM (
    SELECT date_trunc('week', created_at AT TIME ZONE 'UTC')::date AS week,
           student_id, assignment_id, max(score) AS best
    FROM grades GROUP BY 1, 2, 3
) weekly GROUP BY week ORDER BY week
"""
LANGUAGES = """
SELECT language, count(*) AS attempts, count(DISTINCT assignment_id) AS assignments,
       (SELECT avg(best) FROM (
           SELECT max(b.score) AS best FROM grades b WHERE b.language = g.language
           GROUP BY b.student_id, b.assignment_id
       ) weighted) AS score
FROM grades g GROUP BY language ORDER BY language
"""


class Analytics:
    def __init__(self, db: Session, actor: User, first: date | None, last: date | None,
                 classroom: UUID | None, assignment: UUID | None, student: UUID | None,
                 language: str | None):
        self.db = db
        db.execute(text("SET LOCAL statement_timeout = '3s'"))
        self.role = actor.role
        today = db.execute(text("SELECT (now() AT TIME ZONE 'UTC')::date")).scalar_one()
        last = last or today
        first = first or last - timedelta(days=min(89, (last - date.min).days))
        if first > last or last > today or (last - first).days >= 366:
            raise ApiError(422, "analytics_date_range", "Use a valid UTC date range of up to 366 days.")
        self.params = dict(actor=actor.id, classroom=classroom, assignment=assignment,
                           student=actor.id if actor.role == Role.STUDENT else student,
                           language=language, start=datetime.combine(first, time.min, timezone.utc),
                           end=datetime.combine(last + timedelta(days=1), time.min, timezone.utc))
        self.period = {"start": first, "end": last, "language": language}
        if (actor.role != Role.TEACHER and student is not None) or (
            actor.role == Role.ADMIN and (classroom is not None or assignment is not None)
        ):
            raise ApiError(422, "analytics_filters", "This filter is unavailable for your role.")
        if actor.role == Role.TEACHER and classroom is None:
            raise ApiError(422, "analytics_classroom_required", "Choose an owned classroom.")
        scope = ["(CAST(:classroom AS uuid) IS NULL OR c.id = :classroom)"]
        if actor.role == Role.TEACHER:
            scope.append("c.teacher_id = :actor")
        elif actor.role == Role.STUDENT:
            scope.append("""EXISTS (SELECT 1 FROM classroom_memberships m
                         WHERE m.classroom_id = c.id AND m.student_id = :actor AND m.removed_at IS NULL)""")
        self.base = BASE.format(rooms=" AND ".join(scope))
        missing = ApiError(404, "analytics_scope_unavailable", "The requested scope is unavailable.")
        if classroom and not self.rows("SELECT id FROM rooms LIMIT 1"):
            raise missing
        if assignment:
            lookup = ("SELECT v.assignment_id FROM assignments_in_scope a JOIN assignment_versions v "
                      "ON v.assignment_id = a.id WHERE v.published_at IS NOT NULL LIMIT 1"
                      if actor.role == Role.STUDENT else "SELECT id FROM assignments_in_scope LIMIT 1")
            if not self.rows(lookup):
                raise missing
        if student and not self.rows("""
            SELECT student_id FROM roster UNION ALL
            SELECT m.student_id FROM classroom_memberships m JOIN rooms r ON r.id = m.classroom_id
            WHERE m.student_id = :student LIMIT 1
        """):
            raise missing

    def rows(self, query: str, *, limit: int = 100, offset: int = 0):
        try:
            records = self.db.execute(text(self.base + query), self.params | {"limit": limit, "offset": offset})
            return [dict(row) for row in records.mappings()]
        except DBAPIError as failure:
            if getattr(failure.orig, "sqlstate", None) == "57014":
                raise ApiError(503, "analytics_query_timeout", "The analytics query timed out. Narrow its filters.") from None
            raise

    def overview(self, limit: int, offset: int):
        summary = self.rows(SUMMARY)[0]
        result = {"period": self.period, "summary": summary}
        if self.role == Role.ADMIN:
            return result | {
                "accounts": self.rows("SELECT role AS category, count(*) AS count FROM users WHERE is_active GROUP BY role ORDER BY role"),
                "classrooms": self.rows("""SELECT CASE WHEN archived_at IS NULL THEN 'active' ELSE 'archived' END AS category,
                                         count(*) AS count FROM rooms GROUP BY 1 ORDER BY 1"""),
                "assignments": self.rows("""
                    SELECT CASE WHEN a.archived_at IS NOT NULL THEN 'archived'
                                WHEN v.published_at IS NULL THEN 'draft' ELSE 'published' END AS category,
                           count(*) AS count
                    FROM assignments_in_scope a JOIN LATERAL (
                        SELECT language, published_at FROM assignment_versions
                        WHERE assignment_id = a.id ORDER BY number DESC LIMIT 1
                    ) v ON TRUE
                    WHERE CAST(:language AS text) IS NULL OR v.language = :language
                    GROUP BY 1 ORDER BY 1
                """),
                "statuses": self.rows("SELECT status AS category, count(*) AS count FROM activity GROUP BY status ORDER BY status"),
            }
        result.update(concepts=self.rows(CONCEPTS, limit=limit, offset=offset), trend=self.rows(TREND),
                      languages=self.rows(LANGUAGES), recent=self.rows(HISTORY, limit=10))
        if self.role == Role.STUDENT:
            return result | {"practice": self.rows(PRACTICE)}
        return result | {
            "students": self.rows(STUDENTS, limit=limit, offset=offset),
            "assignments": self.rows(ASSIGNMENTS, limit=limit, offset=offset),
            "errors": self.rows(ERRORS),
            "distribution": self.rows("""
                SELECT least(floor(best / 20)::int, 4) * 20 AS lower, count(*) AS count
                FROM pairs GROUP BY 1 ORDER BY 1
            """),
        }
