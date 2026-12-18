import types

from cbam_agent import llm


def test_gemini_list_filters_and_orders(monkeypatch):
    from google import genai

    names = ["models/gemini-3.8-flash", "models/gemini-embedding-002", "models/gemini-4-hydrogen",
             "models/gemini-9-new", "models/gemini-x-tts"]

    class FakeModels:
        def list(self):
            return [types.SimpleNamespace(name=n, supported_actions=["generateContent"]) for n in names]

    class FakeClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)
    assert llm.list_models("Gemini", "k") == ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-9-new"]


def test_claude_list_puts_default_first(monkeypatch):
    import anthropic

    class FakeClient:
        def __init__(self, api_key):
            self.models = types.SimpleNamespace(list=lambda limit: [types.SimpleNamespace(id=i) for i in
                                                                    ["claude-sonnet-5-5", "claude-opus-5-5"]])

    monkeypatch.setattr(anthropic, "Anthropic", FakeClient)
    assert llm.list_models("Claude", "k")[0] == "claude-opus-5-5"


def test_missing_key():
    import pytest
    with pytest.raises(llm.LLMError):
        llm.list_models("Claude", "")
