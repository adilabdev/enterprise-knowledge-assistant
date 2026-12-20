import pytest

from app.retrieval.client import QdrantUnavailable, connect


def test_connect_gives_a_clear_error_when_qdrant_is_down():
    with pytest.raises(QdrantUnavailable) as error:
        connect("http://127.0.0.1:1")
    assert "docker compose up" in str(error.value)