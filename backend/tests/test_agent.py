"""Which model the Strands agent uses."""


def test_agent_provider_choice(monkeypatch):
    from paala import agent

    for k in ("BEDROCK_MODEL_ID", "OLLAMA_MODEL"):
        monkeypatch.delenv(k, raising=False)
    assert agent.provider() is None and agent.classify_crop_sensitivity.__wrapped__("kalonji") is None
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:1.5b")
    assert agent.provider() == "ollama"
    monkeypatch.setenv("BEDROCK_MODEL_ID", "some-model")
    assert agent.provider() == "bedrock"  # the deployed stack wins
