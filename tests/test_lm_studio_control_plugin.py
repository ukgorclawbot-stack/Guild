from plugins.lm_studio_control.plugin import LMStudioControlPlugin


class DummyClient:
    def __init__(self) -> None:
        self.base_url = "http://lmstudio.local"
        self.chat_calls: list[dict] = []

    def is_available(self) -> bool:
        return True

    def list_models(self):
        return [{"id": "dummy"}]

    def chat(self, messages, model=None, temperature=0.2, max_tokens=256):
        self.chat_calls.append(
            {
                "messages": messages,
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        )
        return {"content": "pong", "model": model or "dummy"}


def test_lmstudio_chat_direct():
    plugin = LMStudioControlPlugin()
    plugin._client = DummyClient()
    result = plugin.chat({"prompt": "ping"})
    assert result["ok"] is True
    assert result["provider"] == "direct"
    assert result["content"] == "pong"
    assert plugin._client.chat_calls
    assert plugin._client.chat_calls[0]["messages"][0]["content"] == "ping"


def test_lmstudio_chat_local_agent():
    plugin = LMStudioControlPlugin()

    def fake_request(*_, **__):
        return True, {"choices": [{"message": {"content": "local"}}]}

    plugin._local_agent_request = fake_request
    result = plugin.chat(
        {"messages": [{"role": "user", "content": "ping"}], "via": "local_agent"}
    )
    assert result["ok"] is True
    assert result["provider"] == "local_agent"
    assert result["content"] == "local"


def test_lmstudio_responses_strips_internal_fields():
    plugin = LMStudioControlPlugin()
    captured: dict = {}

    def fake_request(*_, payload=None, **__):
        captured["payload"] = payload
        return True, {"id": "resp_1"}

    plugin._local_agent_request = fake_request
    result = plugin.openai_responses(
        {
            "via": "local_agent",
            "input": "hello",
            "local_agent_token": "secret",
        }
    )
    assert result["ok"] is True
    assert result["provider"] == "local_agent"
    assert "via" not in captured["payload"]
    assert "local_agent_token" not in captured["payload"]
