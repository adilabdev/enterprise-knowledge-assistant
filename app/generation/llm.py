import httpx


class LLMUnavailable(RuntimeError):
    pass


class OllamaLLM:
    def __init__(self, model="qwen2.5:3b", base_url="http://127.0.0.1:11434", timeout=300.0, client=None):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.client = client or httpx.Client()

    def chat(self, messages):
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0, "num_ctx": 4096},
        }
        try:
            response = self.client.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
            response.raise_for_status()
        except httpx.ConnectError as error:
            raise LLMUnavailable(
                f"Ollama'ya ulaşılamadı: {self.base_url}. Çalışıyor mu? Dene: ollama serve"
            ) from error
        except httpx.HTTPStatusError as error:
            raise LLMUnavailable(
                f"Ollama hata döndürdü ({error.response.status_code}): {error.response.text[:200]}"
            ) from error
        return response.json()["message"]["content"].strip()


class FakeLLM:
    def __init__(self, reply="Cevap [1]."):
        self.reply = reply
        self.calls = []

    def chat(self, messages):
        self.calls.append(messages)
        return self.reply