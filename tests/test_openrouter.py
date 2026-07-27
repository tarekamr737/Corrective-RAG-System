from __future__ import annotations

import pytest

from rag.config import OpenRouterSettings
from rag.openrouter import OpenRouterClient, OpenRouterError


def _configured_client() -> OpenRouterClient:
    return OpenRouterClient(
        OpenRouterSettings(
            api_key="test-key",
            embedding_model="nvidia/llama-nemotron-embed-vl-1b-v2:free",
        )
    )


def test_llama_nemotron_embeddings_use_provider_specific_input_types() -> None:
    client = _configured_client()
    captured: dict[str, object] = {}

    def fake_post(path: str, payload: dict[str, object]) -> dict[str, object]:
        captured["path"] = path
        captured["payload"] = payload
        return {"data": [{"index": 0, "embedding": [0.2, 0.8]}]}

    client._post = fake_post  # type: ignore[method-assign]

    result = client.embed_texts(["lecture chunk"], input_type="search_document")

    assert result == [[0.2, 0.8]]
    assert captured["path"] == "/embeddings"
    assert captured["payload"] == {
        "model": "nvidia/llama-nemotron-embed-vl-1b-v2:free",
        "input": ["lecture chunk"],
        "input_type": "passage",
        "encoding_format": "float",
    }


def test_chat_includes_an_optional_response_format() -> None:
    client = _configured_client()
    captured: dict[str, object] = {}

    def fake_post(path: str, payload: dict[str, object]) -> dict[str, object]:
        captured["path"] = path
        captured["payload"] = payload
        return {"choices": [{"message": {"content": "{}"}}]}

    client._post = fake_post  # type: ignore[method-assign]

    assert client.chat([{"role": "user", "content": "Return JSON."}], response_format={"type": "json_object"}) == "{}"
    assert captured["path"] == "/chat/completions"
    assert captured["payload"]["response_format"] == {"type": "json_object"}


def test_provider_error_payload_is_not_mistaken_for_a_valid_response() -> None:
    class Response:
        ok = True
        status_code = 200

        @staticmethod
        def json() -> dict[str, object]:
            return {"error": {"code": 400, "message": "invalid parameter"}}

    class Session:
        @staticmethod
        def post(*_args, **_kwargs) -> Response:
            return Response()

    client = _configured_client()
    client.session = Session()  # type: ignore[assignment]

    with pytest.raises(OpenRouterError, match="provider error 400"):
        client._post("/embeddings", {"input": "probe"})
