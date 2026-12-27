from fastapi.testclient import TestClient

from app.api import health
from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_returns_503_when_a_dependency_is_down(monkeypatch):
    # Gercek veritabani gerekmesin diye kontrol fonksiyonlarini sahtesiyle degistiriyoruz
    monkeypatch.setattr(health, "check_postgres", lambda: True)
    monkeypatch.setattr(health, "check_qdrant", lambda: False)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"postgres": True, "qdrant": False, "models": False}