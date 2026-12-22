import logging
import os
from pathlib import Path
from uuid import UUID

import uvicorn
from fastapi import HTTPException

from analysis_service.analysis import AnalysisService
from analysis_service.repository import SQLiteReports
from common.client import request
from common.contracts import (
    AnalysisRequest,
    AssignmentId,
    AssignmentSummary,
    BuildReport,
    Submission,
)
from common.web import UPSTREAM_ERRORS, create_app

ROOT = Path(__file__).resolve().parent.parent


def load_submission(submission_id: UUID) -> tuple[Submission, bytes]:
    submission = request("Store", "GET", f"/submissions/{submission_id}", Submission)
    content = request("Store", "GET", f"/artifacts/{submission.artifact_id}", bytes)
    return submission, content


app = create_app("Analysis", "Внутреннее API. Проверка сдач, отчёты и сводки по заданиям.")
directory = Path(os.getenv("ANALYSIS_DIR", ROOT / "data" / "analysis"))
directory.mkdir(parents=True, exist_ok=True)
reports = SQLiteReports(directory / "analysis.db")
service = AnalysisService(reports, load_submission)


@app.post(
    "/reports",
    summary="Проверить сдачу или вернуть существующий отчёт",
    responses={404: {"description": "Сдача или файл не найдены"}, **UPSTREAM_ERRORS},
)
def analyze(body: AnalysisRequest) -> BuildReport:
    report = service.analyze(body.submission_id)
    logging.getLogger("uvicorn.error").info("Сдача %s — %s", report.submission_id, report.status)
    return report


@app.get(
    "/reports/{submission_id}",
    summary="Получить сохранённый отчёт",
    responses={404: {"description": "Отчёт не найден"}},
)
def get_report(submission_id: UUID) -> BuildReport:
    report = reports.get(submission_id)
    if report is None:
        raise HTTPException(404, "Отчёт для этой сдачи не найден")
    return report


@app.get("/assignments/{assignment_id}/reports", summary="Только сохранённые отчёты по заданию")
def list_reports(assignment_id: AssignmentId) -> list[BuildReport]:
    return reports.for_assignment(assignment_id)


@app.get(
    "/assignments/{assignment_id}/summary",
    summary="Сводка по всем попыткам, включая сдачи без отчёта",
    responses=UPSTREAM_ERRORS,
)
def get_summary(assignment_id: AssignmentId) -> AssignmentSummary:
    """Запрашивает в Store только метаданные сдач. При сбое Store возвращает ошибку."""
    submissions = request(
        "Store", "GET", "/submissions", list[Submission], params={"assignment_id": assignment_id}
    )
    return service.summary(assignment_id, submissions)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8002)
