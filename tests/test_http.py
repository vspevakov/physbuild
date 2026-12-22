from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from uuid import uuid4
from zipfile import ZipFile


def send(api, assignment, name="main.py", content=b"print(1)", student="Иван"):
    return api.post(
        "/submissions",
        data={"student_id": student, "assignment_id": assignment},
        files={"file": (name, content)},
    )


def test_submission_download_report_and_summary(api, cluster):
    archive = BytesIO()
    with ZipFile(archive, "w") as zip_file:
        zip_file.writestr("src/main.py", "print('Hello')")
    response = send(api, "ДЗ 2", "работа.zip", archive.getvalue())
    assert response.status_code == 201
    result = response.json()
    assert result["student_id"] == "Иван" and result["assignment_id"] == "ДЗ 2"
    assert result["filename"] == "работа.zip" and result["created_at"]
    assert result["report"]["status"] == "passed" and result["report"]["success"] is True
    assert result["report"]["submission_id"] == result["submission_id"]
    store = cluster.urls["store_service"]
    file_url = f"{store}/artifacts/{result['artifact_id']}"
    assert api.get(file_url).content == archive.getvalue()
    report_url = f"/submissions/{result['submission_id']}/report"
    assert api.get(report_url).json() == result["report"]

    failed = send(api, "ДЗ 2", "работа.zip", b"broken")
    assert failed.status_code == 201
    assert failed.json()["report"]["success"] is False
    assert failed.json()["submission_id"] != result["submission_id"]
    assert send(api, "ДЗ 2", "main.py", b"", student="Мария").status_code == 201
    assert send(api, "other").status_code == 201

    summary = api.get("/assignments/ДЗ 2/reports").json()
    assert (summary["total"], summary["passed"], summary["failed"], summary["not_checked"]) == (
        3,
        1,
        2,
        0,
    )
    assert [row["student_id"] for row in summary["reports"]] == ["Иван", "Иван", "Мария"]
    assert [row["status"] for row in summary["reports"]] == ["passed", "failed", "failed"]
    assert api.get("/assignments/empty/reports").json()["reports"] == []

    # Данные должны пережить перезапуск.
    with cluster.offline("store_service"), cluster.offline("analysis_service"):
        pass
    assert api.get(file_url).content == archive.getvalue()
    assert api.get(report_url).json() == result["report"]
    assert api.get("/assignments/ДЗ 2/reports").json() == summary


def test_analysis_builds_summary_without_gateway(api, cluster):
    assignment = "separate-summary"
    completed = send(api, assignment).raise_for_status().json()
    analysis_url = cluster.urls["analysis_service"] + f"/assignments/{assignment}"
    with cluster.offline("gateway"):
        # Добавляем сдачу без отчёта.
        pending = (
            api.post(
                cluster.urls["store_service"] + "/artifacts",
                data={"student_id": "Иван", "assignment_id": assignment},
                files={"file": ("second.py", b"pass")},
            )
            .raise_for_status()
            .json()
        )
        summary = api.get(analysis_url + "/summary").raise_for_status().json()
        assert api.get(analysis_url + "/reports").json() == [completed["report"]]

    assert api.get(f"/assignments/{assignment}/reports").json() == summary
    assert summary["total"] == 2 and summary["passed"] == summary["not_checked"] == 1
    first, second = summary["reports"]
    assert first["submission_id"] == completed["submission_id"]
    assert second["submission_id"] == pending["submission_id"]
    assert second["status"] == "not_checked" and second["success"] is None


def test_store_down(api, cluster):
    saved = send(api, "store-outage").raise_for_status().json()
    analysis_url = cluster.urls["analysis_service"] + "/assignments/store-outage"
    with cluster.offline("store_service"):
        response = send(api, "no-store")
        assert response.status_code == 503
        assert "Store" in response.json()["detail"]
        assert "submission_id" not in response.json()
        # Без Store доступны только готовые отчёты.
        assert api.get(analysis_url + "/reports").json() == [saved["report"]]
        for path in (analysis_url + "/summary", "/assignments/store-outage/reports"):
            error = api.get(path)
            assert error.status_code == 503
            assert "Store" in error.json()["detail"]
    assert api.get("/assignments/no-store/reports").json()["total"] == 0


def test_recover_after_analysis_failure(api, cluster):
    with cluster.offline("analysis_service"):
        response = send(api, "restore")
        assert response.status_code == 503 and "Analysis" in response.json()["detail"]
        submission_id = response.json()["submission_id"]
        assert api.get("/assignments/restore/reports").status_code == 503
    url = f"/submissions/{submission_id}/report"
    assert api.get(url).status_code == 404
    pending = api.get("/assignments/restore/reports").json()
    assert pending["not_checked"] == 1
    assert pending["reports"][0]["success"] is None
    assert pending["reports"][0]["status"] == "not_checked"

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: api.post(url), range(4)))
    saved = api.get(url).json()
    assert saved["success"] is True
    assert all(r.status_code == 200 and r.json() == saved for r in results)
    assert api.post(url).json() == saved
    reports = api.get(cluster.urls["analysis_service"] + "/assignments/restore/reports").json()
    assert reports == [saved]
    summary = api.get("/assignments/restore/reports").json()
    assert summary["total"] == summary["passed"] == 1 and summary["not_checked"] == 0


def test_invalid_input_and_unknown_ids(api, cluster):
    assert send(api, "validation", student="  ").status_code == 422
    assert send(api, "../bad").status_code == 422
    assert (
        api.post(
            "/submissions", data={"student_id": "A", "assignment_id": "validation"}
        ).status_code
        == 422
    )
    assert send(api, "validation", content=b"x" * (10 * 1024 * 1024 + 1)).status_code == 413
    assert api.get("/assignments/validation/reports").json()["total"] == 0
    missing = f"/submissions/{uuid4()}/report"
    assert api.get(missing).status_code == api.post(missing).status_code == 404
    assert api.get(cluster.urls["store_service"] + f"/artifacts/{uuid4()}").status_code == 404
    assert api.get("/submissions/bad/report").status_code == 422


def test_key_operations_in_swagger(api, cluster):
    expected = {
        "gateway": [
            "post /submissions",
            "get /submissions/{submission_id}/report",
            "post /submissions/{submission_id}/report",
            "get /assignments/{assignment_id}/reports",
        ],
        "store_service": [
            "post /artifacts",
            "get /artifacts/{artifact_id}",
            "get /submissions/{submission_id}",
            "get /submissions",
        ],
        "analysis_service": [
            "post /reports",
            "get /reports/{submission_id}",
            "get /assignments/{assignment_id}/reports",
            "get /assignments/{assignment_id}/summary",
        ],
    }
    for name, url in cluster.urls.items():
        assert "SwaggerUIBundle" in api.get(url + "/docs").text
        schema = api.get(url + "/openapi.json").json()
        for action in expected[name]:
            method, path = action.split()
            assert schema["paths"][path][method]["summary"]
        if name != "analysis_service":
            path = "/submissions" if name == "gateway" else "/artifacts"
            body = schema["paths"][path]["post"]["requestBody"]["content"]["multipart/form-data"]
            form = schema["components"]["schemas"][body["schema"]["$ref"].split("/")[-1]]
            assert set(form["required"]) == {"file", "student_id", "assignment_id"}
            assert form["properties"]["file"]["format"] == "binary"
