from filings_rag.config import Settings, make_anthropic_client


def test_api_key_in_dotenv_reaches_the_client(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("ANTHROPIC_API_KEY=sk-ant-from-dotenv\n")
    settings = Settings()
    assert settings.anthropic_api_key.get_secret_value() == "sk-ant-from-dotenv"
    assert make_anthropic_client(settings).api_key == "sk-ant-from-dotenv"


def test_key_is_hidden_when_settings_are_printed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret")
    assert "sk-ant-secret" not in repr(Settings())


def test_without_a_key_the_sdk_default_lookup_is_used(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    settings = Settings()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-exported")
    assert make_anthropic_client(settings).api_key == "sk-ant-exported"
