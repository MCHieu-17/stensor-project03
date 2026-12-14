from fastapi.testclient import TestClient
from stensor_agent_kit import create_agent_app


def test_health_and_manifest():
    client = TestClient(create_agent_app(name="demo", department="demo"))
    assert client.get("/health").json() == {"status": "ok", "name": "demo"}
    manifest = client.get("/manifest").json()
    assert manifest["department"] == "demo"
    assert manifest["capabilities"] == []
