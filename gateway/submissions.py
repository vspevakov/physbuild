from uuid import UUID

from common.client import ServiceError, request
from common.contracts import BuildReport, Submission


class SubmissionResult(Submission):
    report: BuildReport


def analyze(submission_id: UUID) -> BuildReport:
    payload = {"submission_id": str(submission_id)}
    return request("Analysis", "POST", "/reports", BuildReport, json=payload)


def submit(student_id: str, assignment_id: str, filename: str, content: bytes) -> SubmissionResult:
    submission = request(
        "Store",
        "POST",
        "/artifacts",
        Submission,
        data={"student_id": student_id, "assignment_id": assignment_id},
        files={"file": (filename, content, "application/octet-stream")},
    )
    try:
        report = analyze(submission.submission_id)
    except ServiceError as exc:
        exc.submission_id = submission.submission_id
        exc.message = f"Сдача сохранена. {exc.message}."
        raise
    return SubmissionResult(**submission.model_dump(), report=report)
