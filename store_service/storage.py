from pathlib import Path
from uuid import UUID

from sqlalchemy import Column, MetaData, String, Table, Uuid, create_engine, select

from common.contracts import Submission

metadata = MetaData()
submissions = Table(
    "submissions",
    metadata,
    Column("submission_id", Uuid, primary_key=True),
    Column("artifact_id", Uuid, unique=True, nullable=False),
    Column("student_id", String, nullable=False),
    Column("assignment_id", String, index=True, nullable=False),
    Column("filename", String, nullable=False),
    Column("created_at", String, nullable=False),
)


class SQLiteSubmissions:
    def __init__(self, path: Path):
        self.engine = create_engine(f"sqlite:///{path}")
        metadata.create_all(self.engine)

    def add(self, submission: Submission) -> None:
        values = submission.model_dump()
        values["created_at"] = submission.created_at.isoformat()
        with self.engine.begin() as conn:
            conn.execute(submissions.insert().values(**values))

    def get(self, submission_id: UUID) -> Submission | None:
        query = select(submissions).where(submissions.c.submission_id == submission_id)
        with self.engine.connect() as conn:
            row = conn.execute(query).mappings().one_or_none()
            return Submission.model_validate(row) if row else None

    def for_assignment(self, assignment_id: str) -> list[Submission]:
        query = (
            select(submissions)
            .where(submissions.c.assignment_id == assignment_id)
            .order_by(submissions.c.created_at)
        )
        with self.engine.connect() as conn:
            return [Submission.model_validate(row) for row in conn.execute(query).mappings()]


class LocalFiles:
    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)

    def _path(self, artifact_id: UUID) -> Path:
        return self.directory / str(artifact_id)

    def write(self, artifact_id: UUID, content: bytes) -> None:
        path = self._path(artifact_id)
        try:
            path.write_bytes(content)
        except OSError:
            path.unlink(missing_ok=True)
            raise

    def read(self, artifact_id: UUID) -> bytes:
        return self._path(artifact_id).read_bytes()

    def delete(self, artifact_id: UUID) -> None:
        self._path(artifact_id).unlink(missing_ok=True)
