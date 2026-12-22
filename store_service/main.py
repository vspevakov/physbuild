import logging
import os
from pathlib import Path
from typing import Annotated
from uuid import UUID

import uvicorn
from fastapi import Form, HTTPException, Response

from common.contracts import AssignmentId, StudentId, Submission
from common.web import SourceFile, create_app, read_upload
from store_service.storage import LocalFiles, SQLiteSubmissions
from store_service.submissions import SubmissionService

ROOT = Path(__file__).resolve().parent.parent

app = create_app("Store", "Внутреннее API. Файлы и метаданные сдач.")
directory = Path(os.getenv("STORE_DIR", ROOT / "data" / "store"))
directory.mkdir(parents=True, exist_ok=True)
repository = SQLiteSubmissions(directory / "store.db")
files = LocalFiles(directory / "uploads")
service = SubmissionService(repository, files)


@app.post(
    "/artifacts",
    status_code=201,
    summary="Сохранить файл и зарегистрировать сдачу",
    responses={413: {"description": "Размер файла превышает 10 МиБ"}},
)
def upload(
    student_id: Annotated[StudentId, Form()],
    assignment_id: Annotated[AssignmentId, Form()],
    file: SourceFile,
) -> Submission:
    filename, content = read_upload(file)
    submission = service.save(student_id, assignment_id, filename, content)
    logging.getLogger("uvicorn.error").info("Сохранена сдача %s", submission.submission_id)
    return submission


@app.get(
    "/artifacts/{artifact_id}",
    summary="Скачать содержимое файла",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            }
        },
        404: {"description": "Файл не найден"},
    },
)
def download(artifact_id: UUID) -> Response:
    try:
        return Response(files.read(artifact_id), media_type="application/octet-stream")
    except FileNotFoundError as exc:
        raise HTTPException(404, "Файл не найден") from exc


@app.get(
    "/submissions/{submission_id}",
    summary="Получить метаданные сдачи",
    responses={404: {"description": "Сдача не найдена"}},
)
def get_submission(submission_id: UUID) -> Submission:
    submission = repository.get(submission_id)
    if submission is None:
        raise HTTPException(404, "Сдача не найдена")
    return submission


@app.get("/submissions", summary="Список сдач по заданию")
def list_submissions(assignment_id: AssignmentId) -> list[Submission]:
    return repository.for_assignment(assignment_id)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)
