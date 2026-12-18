from fastapi.testclient import TestClient


def test_health_and_ready(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    r = client.get("/health/ready")
    assert r.status_code == 200 and r.json()["database"] == "up"


def test_metrics_text(client: TestClient) -> None:
    client.get("/health")
    r = client.get("/metrics")
    assert r.status_code == 200 and "http_requests_total" in r.text


def test_public_config_has_business_values(client: TestClient) -> None:
    body = client.get("/api/v1/config/public").json()
    assert {"market", "currency", "locale", "support", "capture_event"} <= set(body)
    assert body["capture_event"]["event"] in ("dispatch", "delivery")
    assert body["support"]["channels"]


def test_docs_served_outside_production(client: TestClient) -> None:
    assert client.get("/api/v1/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
