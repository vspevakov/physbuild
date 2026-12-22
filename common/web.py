from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .client import ServiceError

MAX_FILE_SIZE = 10 * 1024 * 1024
SourceFile = Annotated[UploadFile, File(description="ZIP или один исходный файл, до 10 МиБ")]


def read_upload(file: UploadFile) -> tuple[str, bytes]:
    name = (file.filename or "").replace("\\", "/").split("/")[-1].strip()
    if not name or len(name) > 255 or not name.isprintable():
        raise HTTPException(422, "Некорректное имя файла")
    content = file.file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, "Файл больше 10 МиБ")
    return name, content


class ErrorResponse(BaseModel):
    detail: str
    submission_id: UUID | None = None


UPSTREAM_ERRORS = {
    502: {"model": ErrorResponse, "description": "Сервис вернул ошибку"},
    503: {"model": ErrorResponse, "description": "Сервис недоступен"},
    504: {"model": ErrorResponse, "description": "Истекло время ожидания сервиса"},
}


def create_app(title: str, description: str) -> FastAPI:
    app = FastAPI(title=f"ФизBuild · {title}", description=description)

    @app.exception_handler(ServiceError)
    async def service_error(request: Request, exc: ServiceError):
        error = ErrorResponse(detail=exc.message, submission_id=exc.submission_id)
        return JSONResponse(
            error.model_dump(mode="json", exclude_none=True), status_code=exc.status
        )

    @app.get("/health", tags=["Сервис"], summary="Проверить, что процесс запущен")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
