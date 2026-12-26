from mkrss import config


def test_defaults(monkeypatch):
    for var in ("DB_PATH", "BASE_URL", "EDITOR_PASSWORD", "SESSION_SECRET"):
        monkeypatch.delenv(var, raising=False)
    cfg = config.load()
    assert cfg.db_path == "data/mkrss.sqlite3"
    assert cfg.base_url == "http://localhost:8000"
    assert cfg.editor_password is None


def test_base_url_trailing_slash_stripped(monkeypatch):
    monkeypatch.setenv("BASE_URL", "https://example.com/")
    assert config.load().base_url == "https://example.com"


def test_empty_password_is_disabled(monkeypatch):
    monkeypatch.setenv("EDITOR_PASSWORD", "")
    assert config.load().editor_password is None


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("DB_PATH", "/tmp/x.sqlite3")
    monkeypatch.setenv("EDITOR_PASSWORD", "hunter2")
    monkeypatch.setenv("SESSION_SECRET", "s")
    cfg = config.load()
    assert (cfg.db_path, cfg.editor_password, cfg.session_secret) == ("/tmp/x.sqlite3", "hunter2", "s")
