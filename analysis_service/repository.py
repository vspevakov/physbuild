from pathlib import Path
from uuid import UUID

from sqlalchemy import Boolean, Column, MetaData, String, Table, Uuid, create_engine, select
from sqlalchemy.dialects.sqlite import insert

from common.contracts import BuildReport

metadata = MetaData()
reports = Table(
    "reports",
    metadata,
    Column("submission_id", Uuid, primary_key=True),
    Column("assignment_id", String, index=True, nullable=False),
    Column("success", Boolean, nullable=False),
    Column("details", String, nullable=False),
    Column("checked_at", String, nullable=False),
)


class SQLiteReports:
    def __init__(self, path: Path):
        self.engine = create_engine(f"sqlite:///{path}")
        metadata.create_all(self.engine)

    def get(self, submission_id: UUID) -> BuildReport | None:
        query = select(reports).where(reports.c.submission_id == submission_id)
        with self.engine.connect() as conn:
            row = conn.execute(query).mappings().one_or_none()
            return BuildReport.model_validate(row) if row else None

    def save_once(self, report: BuildReport) -> BuildReport:
        values = report.model_dump(exclude={"status"})
        values["checked_at"] = report.checked_at.isoformat()
        # При повторе возвращаем первый отчёт.
        query = insert(reports).values(**values)
        query = query.on_conflict_do_nothing(index_elements=["submission_id"])
        lookup = select(reports).where(reports.c.submission_id == report.submission_id)
        with self.engine.begin() as conn:
            conn.execute(query)
            row = conn.execute(lookup).mappings().one()
            return BuildReport.model_validate(row)

    def for_assignment(self, assignment_id: str) -> list[BuildReport]:
        query = (
            select(reports)
            .where(reports.c.assignment_id == assignment_id)
            .order_by(reports.c.checked_at)
        )
        with self.engine.connect() as conn:
            return [BuildReport.model_validate(row) for row in conn.execute(query).mappings()]
