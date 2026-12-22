from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest

from common.client import ServiceError, request
from common.contracts import AssignmentSummary, BuildReport
from gateway import main as gateway
from gateway.submissions import submit
from store_service.storage import LocalFiles
from store_service.submissions import SubmissionService


def test_gateway_forwards_summary_in_one_call(monkeypatch):
    upstream = Mock()
    monkeypatch.setattr(gateway, "request", upstream)
    assert gateway.get_summary("hw-2") is upstream.return_value
    upstream.assert_called_once_with(
        "Analysis", "GET", "/assignments/hw-2/summary", AssignmentSummary
    )


def test_cleanup_after_database_error(tmp_path):
    class BrokenRepository:
        def add(self, submission):
            raise RuntimeError("Ошибка БД")

    service = SubmissionService(BrokenRepository(), LocalFiles(tmp_path))
    with pytest.raises(RuntimeError, match="Ошибка БД"):
        service.save("student", "lab", "main.py", b"pass")
    assert list(tmp_path.iterdir()) == []


def test_timeout_after_storage_preserves_id(monkeypatch):
    stored = {
        "submission_id": str(uuid4()),
        "artifact_id": str(uuid4()),
        "student_id": "id",
        "assignment_id": "lab",
        "filename": "file.py",
        "created_at": "2026-01-01T10:00:00Z",
    }
    http = Mock(side_effect=[httpx.Response(201, json=stored), httpx.ReadTimeout("timeout")])
    monkeypatch.setattr(httpx, "request", http)
    with pytest.raises(ServiceError) as error:
        submit("id", "lab", "file.py", b"pass")
    assert error.value.status == 504
    assert "Analysis" in error.value.message
    assert str(error.value.submission_id) == stored["submission_id"]
    assert http.call_count == 2


@pytest.mark.parametrize(
    "response", [httpx.Response(500), httpx.Response(200, json={"wrong": "format"})]
)
def test_bad_upstream_response_is_502(monkeypatch, response):
    monkeypatch.setattr(httpx, "request", Mock(return_value=response))
    with pytest.raises(ServiceError) as error:
        request("Analysis", "GET", "/reports/example", BuildReport)
    assert error.value.status == 502 and "Analysis" in error.value.message
