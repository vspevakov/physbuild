from typing import Annotated
from uuid import UUID

import uvicorn
from fastapi import Form

from common.client import request
from common.contracts import AssignmentId, AssignmentSummary, BuildReport, StudentId
from common.web import UPSTREAM_ERRORS, SourceFile, create_app, read_upload

from gateway.submissions import SubmissionResult, analyze, submit

app = create_app(
    "API Gateway",
    "Загрузите ZIP или исходник через POST /submissions. "
    "Для сводки используйте тот же assignment_id. Статус failed означает, что работа проверена.",
)


@app.post(
    "/submissions",
    status_code=201,
    tags=["Сдачи"],
    summary="Сдать работу и сразу получить отчёт",
    responses={413: {"description": "Размер файла превышает 10 МиБ"}, **UPSTREAM_ERRORS},
)
def submit_work(
    student_id: Annotated[StudentId, Form(description="Студент, например ivanov")],
    assignment_id: Annotated[AssignmentId, Form(description="Задание, например hw-2")],
    file: SourceFile,
) -> SubmissionResult:
    filename, content = read_upload(file)
    return submit(student_id, assignment_id, filename, content)


@app.get(
    "/submissions/{submission_id}/report",
    tags=["Сдачи"],
    summary="Получить отчёт по сдаче",
    responses={404: {"description": "Отчёт ещё не создан или сдача не найдена"}, **UPSTREAM_ERRORS},
)
def get_report(submission_id: UUID) -> BuildReport:
    return request("Analysis", "GET", f"/reports/{submission_id}", BuildReport)


@app.post(
    "/submissions/{submission_id}/report",
    tags=["Сдачи"],
    summary="Завершить проверку после сбоя",
    responses={404: {"description": "Сдача или файл не найдены"}, **UPSTREAM_ERRORS},
)
def retry_analysis(submission_id: UUID) -> BuildReport:
    return analyze(submission_id)


@app.get(
    "/assignments/{assignment_id}/reports",
    tags=["Преподаватель"],
    summary="Сводка и все попытки по заданию",
    responses=UPSTREAM_ERRORS,
)
def get_summary(assignment_id: AssignmentId) -> AssignmentSummary:
    return request("Analysis", "GET", f"/assignments/{assignment_id}/summary", AssignmentSummary)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
