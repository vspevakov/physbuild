from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

from common.contracts import Submission


class SubmissionRepository(Protocol):
    def add(self, submission: Submission) -> None: ...
    def get(self, submission_id: UUID) -> Submission | None: ...
    def for_assignment(self, assignment_id: str) -> list[Submission]: ...


class FileStorage(Protocol):
    def write(self, artifact_id: UUID, content: bytes) -> None: ...
    def read(self, artifact_id: UUID) -> bytes: ...
    def delete(self, artifact_id: UUID) -> None: ...


class SubmissionService:
    def __init__(self, repository: SubmissionRepository, files: FileStorage):
        self.repository = repository
        self.files = files

    def save(
        self, student_id: str, assignment_id: str, filename: str, content: bytes
    ) -> Submission:
        submission = Submission(
            submission_id=uuid4(),
            artifact_id=uuid4(),
            student_id=student_id,
            assignment_id=assignment_id,
            filename=filename,
            created_at=datetime.now(UTC),
        )
        self.files.write(submission.artifact_id, content)
        try:
            self.repository.add(submission)
        except Exception:
            self.files.delete(submission.artifact_id)
            raise
        return submission
