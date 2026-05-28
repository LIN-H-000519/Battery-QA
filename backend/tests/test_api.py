import os

os.environ["OPENAI_API_KEY"] = ""
os.environ["OPENAI_BASE_URL"] = ""
os.environ["CHAT_MODEL"] = ""
os.environ["EMBEDDING_API_KEY"] = ""
os.environ["EMBEDDING_BASE_URL"] = ""
os.environ["EMBEDDING_MODEL"] = ""
os.environ["MYSQL_HOST"] = ""
os.environ["MYSQL_PORT"] = ""
os.environ["MYSQL_USER"] = ""
os.environ["MYSQL_PASSWORD"] = ""
os.environ["MYSQL_DATABASE"] = ""

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_reports_pdf_inventory():
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["paper_count"] == 10
    assert "vectorstore_chunk_count" in payload
    assert "embedding_dimensions" in payload
    assert payload["llm_configured"] is False
    assert payload["embedding_configured"] is False
    assert payload["mysql_configured"] is False
    assert payload["mysql_available"] is False


def test_documents_status_reports_vectorstore_fields():
    response = client.get("/api/documents/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["paper_count"] == 10
    assert "papers" in payload
    assert "vectorstore_chunk_count" in payload
    assert "embedding_dimensions" in payload


def test_database_summary_gracefully_reports_unconfigured_mysql():
    response = client.get("/api/database/summary")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"]["configured"] is False
    assert payload["counts"] == {}


def test_chat_returns_configuration_error_without_llm():
    response = client.post("/api/chat", json={"question": "What is lithium metal battery electrolyte design?"})
    assert response.status_code == 503
    assert "configured" in response.json()["detail"]


def test_ingest_returns_configuration_error_without_embedding():
    response = client.post("/api/documents/ingest")
    assert response.status_code == 503
    assert "Embedding is not configured" in response.json()["detail"]


def test_document_search_returns_configuration_error_without_embedding():
    response = client.post("/api/documents/search", json={"question": "锂枝晶如何抑制？"})
    assert response.status_code == 503
    assert "Embedding is not configured" in response.json()["detail"]


def test_predict_accepts_cycle_soh_csv():
    csv_content = "cycle,soh\n0,100\n100,98\n200,96\n300,94\n400,92\n"
    response = client.post(
        "/api/predict",
        files={"file": ("sample.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["file_name"] == "sample.csv"
    assert payload["method"] in {"semi_empirical_smoothed", "linear_degradation_fallback"}
    assert len(payload["observed_points"]) == 5
    assert len(payload["smoothed_points"]) == 5
    assert len(payload["predicted_points"]) == 120
    assert len(payload["key_predictions"]) >= 4
    assert any(point["cycle"] == 1000.0 for point in payload["key_predictions"])
    assert payload["model_note"].startswith("Task 1")
    assert "mae" in payload["metrics"]
    assert "rmse" in payload["metrics"]
    assert "model_parameters" in payload


def test_predict_normalizes_ratio_soh_csv():
    csv_content = "Cycle index,SOH\n1,1.0\n2,0.99\n3,0.98\n"
    response = client.post(
        "/api/predict",
        files={"file": ("ratio.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["observed_points"][0]["soh"] == 100.0
    assert payload["observed_points"][-1]["soh"] == 98.0


def test_predict_rejects_out_of_range_soh_csv():
    csv_content = "cycle,soh\n0,100\n100,150\n"
    response = client.post(
        "/api/predict",
        files={"file": ("bad.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 400
    assert "SOH values" in response.json()["detail"]
