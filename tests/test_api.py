from fastapi.testclient import TestClient
from api import app

def test_api_auth(monkeypatch):
    monkeypatch.setenv("BACKEND_TOKEN","test-token-not-secret")
    client=TestClient(app)
    assert client.get("/health").status_code==200
    assert client.get("/hardware").status_code==403
    assert client.get("/hardware",headers={"Authorization":"Bearer test-token-not-secret"}).status_code==200
