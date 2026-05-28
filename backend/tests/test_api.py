import os

os.environ["OPENAI_API_KEY"] = ""
os.environ["OPENAI_BASE_URL"] = ""
os.environ["CHAT_MODEL"] = ""
os.environ["EMBEDDING_API_KEY"] = ""
os.environ["EMBEDDING_BASE_URL"] = ""
os.environ["EMBEDDING_MODEL"] = ""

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


def test_chat_returns_configuration_error_without_llm():
    response = client.post("/api/chat", json={"question": "What is lithium metal battery electrolyte design?"})
    assert response.status_code == 503
    assert "configured" in response.json()["detail"]


def test_ingest_returns_configuration_error_without_embedding():
    response = client.post("/api/documents/ingest")
    assert response.status_code == 503
    assert "Embedding is not configured" in response.json()["detail"]


def test_predict_accepts_cycle_soh_csv():
    csv_content = "cycle,soh\n0,100\n100,97\n200,94\n300,91\n"
    response = client.post(
        "/api/predict",
        files={"file": ("sample.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["file_name"] == "sample.csv"
    assert len(payload["observed_points"]) == 4
    assert len(payload["predicted_points"]) == 120
    assert len(payload["key_predictions"]) == 3
    assert payload["key_predictions"][-1]["cycle"] == 800.0
