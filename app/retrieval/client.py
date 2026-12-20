from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException


class QdrantUnavailable(RuntimeError):
    pass


def connect(url, probe_timeout=3, timeout=60):
    probe = QdrantClient(url=url, timeout=probe_timeout)
    try:
        probe.get_collections()
    except ResponseHandlingException as error:
        raise QdrantUnavailable(
            f"Qdrant'a ulaşılamadı: {url}. Çalışıyor mu? Dene: docker compose up -d qdrant"
        ) from error
    finally:
        probe.close()
    return QdrantClient(url=url, timeout=timeout)