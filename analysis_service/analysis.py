from collections import Counter
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from common.contracts import AssignmentSummary, BuildReport, Submission, SummaryRow

from .checks import check


class ReportRepository(Protocol):
    def get(self, submission_id: UUID) -> BuildReport | None: ...
    def save_once(self, report: BuildReport) -> BuildReport: ...
    def for_assignment(self, assignment_id: str) -> list[BuildReport]: ...


class AnalysisService:
    def __init__(self, reports: ReportRepository, load):
        self.reports = reports
        self.load = load

    def analyze(self, submission_id: UUID) -> BuildReport:
        existing = self.reports.get(submission_id)
        if existing is not None:
            return existing

        submission, content = self.load(submission_id)
        result = check(submission.filename, content)
        report = BuildReport(
            submission_id=submission_id,
            assignment_id=submission.assignment_id,
            success=result.success,
            details=result.details,
            checked_at=datetime.now(UTC),
        )
        return self.reports.save_once(report)

    def summary(self, assignment_id: str, submissions: list[Submission]) -> AssignmentSummary:
        reports = self.reports.for_assignment(assignment_id)
        by_id = {report.submission_id: report for report in reports}

        # У сдачи может ещё не быть отчёта.
        rows = []
        for submission in submissions:
            report = by_id.get(submission.submission_id)
            row = SummaryRow(
                **submission.model_dump(),
                status=report.status if report else "not_checked",
                success=report.success if report else None,
                details=report.details if report else "Нет сохранённого отчёта",
                checked_at=report.checked_at if report else None,
            )
            rows.append(row)

        counts = Counter(row.status for row in rows)
        return AssignmentSummary(
            assignment_id=assignment_id,
            total=len(rows),
            passed=counts["passed"],
            failed=counts["failed"],
            not_checked=counts["not_checked"],
            reports=rows,
        )
