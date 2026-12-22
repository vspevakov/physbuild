import os
from uuid import UUID

import httpx
from pydantic import TypeAdapter, ValidationError

URLS = {
    "Store": os.getenv("STORE_URL", "http://127.0.0.1:8001").rstrip("/"),
    "Analysis": os.getenv("ANALYSIS_URL", "http://127.0.0.1:8002").rstrip("/"),
}
TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "5"))


class ServiceError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message
        self.submission_id: UUID | None = None


def request(service: str, method: str, path: str, result_type, **kwargs):
    url = URLS[service] + path
    try:
        response = httpx.request(method, url, timeout=TIMEOUT, trust_env=False, **kwargs)
    except httpx.TimeoutException as exc:
        raise ServiceError(504, f"{service} не ответил вовремя") from exc
    except httpx.RequestError as exc:
        raise ServiceError(503, f"{service} недоступен") from exc

    if response.is_success:
        if result_type is bytes:
            return response.content
        try:
            return TypeAdapter(result_type).validate_json(response.content)
        except ValidationError as exc:
            raise ServiceError(502, f"{service} вернул некорректный ответ") from exc

    status = response.status_code
    if status in {404, 413, 422, 502, 503, 504}:
        try:
            detail = response.json().get("detail")
        except (ValueError, AttributeError):
            detail = None
        if isinstance(detail, str):
            raise ServiceError(status, detail)
    raise ServiceError(502, f"{service} вернул ошибку HTTP {status}")
