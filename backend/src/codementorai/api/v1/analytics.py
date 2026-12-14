import csv
from datetime import date
from io import StringIO
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from codementorai.analytics.service import ASSIGNMENTS, CONCEPTS, HISTORY, STUDENTS, SUMMARY, Analytics
from codementorai.api.errors import ApiError, no_cache
from codementorai.auth.access import DB, require_roles
from codementorai.auth.models import Role, User

router = APIRouter(prefix="/analytics", tags=["Analytics"], dependencies=[Depends(no_cache)])
Actor = Annotated[User, Depends(require_roles(Role.STUDENT, Role.TEACHER, Role.ADMIN))]
EXPORT_LIMIT = 1000


def analytics(db: DB, actor: Actor, start: date | None = None, end: date | None = None,
              classroom_id: UUID | None = None, assignment_id: UUID | None = None,
              student_id: UUID | None = None, language: Literal["python", "c"] | None = None):
    return Analytics(db, actor, start, end, classroom_id, assignment_id, student_id, language)


ReadModel = Annotated[Analytics, Depends(analytics)]


@router.get("")
def overview(data: ReadModel, limit: Annotated[int, Query(ge=1, le=100)] = 20,
             offset: Annotated[int, Query(ge=0, le=10000)] = 0):
    return data.overview(limit, offset)


def spreadsheet_value(value):
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@", "\uff1d", "\uff0b", "\uff0d", "\uff20"))
    ):
        return "'" + value
    return value


@router.get("/reports/{report}")
def export(data: ReadModel, report: Literal["progress", "history", "concepts", "classroom", "assignments", "students", "overview"]):
    allowed = {Role.STUDENT: {"progress", "history", "concepts"},
               Role.TEACHER: {"classroom", "assignments", "students", "concepts"},
               Role.ADMIN: {"overview"}}
    if report not in allowed[data.role]:
        raise ApiError(403, "forbidden", "Permission denied.")
    tables = {
        "history": (HISTORY, "id title assignment_id version_id language status created_at score verdict"),
        "concepts": (CONCEPTS, "tag assignments observations score recent band"),
        "assignments": (ASSIGNMENTS, "id title difficulty language participating solved score active_students roster_participating roster_solved"),
        "students": (STUDENTS, "student_id full_name attempted solved score"),
    }
    if report in tables:
        query, columns = tables[report]
        rows = data.rows(query, limit=EXPORT_LIMIT + 1)
        fields = columns.split()
    else:
        if report == "overview":
            overview = data.overview(1, 0)
        else:
            overview = {"summary": data.rows(SUMMARY)[0]}
        rows = [{"section": "summary", "metric": k, "value": v} for k, v in overview["summary"].items()]
        for section in ("accounts", "classrooms", "assignments", "statuses"):
            rows.extend({"section": section, "metric": r["category"], "value": r["count"]}
                        for r in overview.get(section, []))
        fields = ["section", "metric", "value"]
    if len(rows) > EXPORT_LIMIT:
        raise ApiError(422, "analytics_export_limit", "This report exceeds 1000 rows. Narrow its filters.")
    fields = ["period_start_utc", "period_end_utc", *fields]
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(fields)
    for row in rows:
        writer.writerow([data.period["start"], data.period["end"],
                         *(spreadsheet_value(row.get(field)) for field in fields[2:])])
    return Response(stream.getvalue(), media_type="text/csv", headers={
        "Cache-Control": "no-store",
        "Content-Disposition": f'attachment; filename="{report}-{data.period["end"]}.csv"',
    })
