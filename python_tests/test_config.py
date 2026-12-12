"""Moving settings must not change where credentials and cache are resolved."""

from pathlib import Path

from menu_api.core import config


def test_settings_stay_at_repository_root():
    root = Path(__file__).resolve().parents[1]
    assert config.ROOT == root
    assert config.Settings().cache_path == str(root / "python-cache.db")


def test_settings_load_dotenv_with_environment_overrides(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    (tmp_path / ".env").write_text(
        "API_KEY=file-key\nOPENAI_API_KEY=test-only-key\n"
        "OPENAI_MODEL=file-model\nLOG_LEVEL=debug\n"
        "REQUEST_TIMEOUT_SECONDS=12\nMAX_PAGE_BYTES=1000\n",
        encoding="utf-8",
    )
    for key in (
        "API_KEY",
        "OPENAI_API_KEY",
        "OPENAI_MODEL",
        "LOG_LEVEL",
        "REQUEST_TIMEOUT_SECONDS",
        "MAX_PAGE_BYTES",
        "PYTHON_CACHE_PATH",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("API_KEY", "environment-key")
    settings = config.Settings.load()
    assert settings.api_key == "environment-key"
    assert settings.openai_api_key == "test-only-key"
    assert settings.model == "file-model"
    assert settings.log_level == "DEBUG"
    assert settings.request_timeout == 12
    assert settings.max_page_bytes == 1000
    assert settings.cache_path == str(tmp_path / "python-cache.db")
