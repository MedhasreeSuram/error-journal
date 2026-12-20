import pytest


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Every test gets its own empty database, never your real journal."""
    monkeypatch.setenv("EJ_DB", str(tmp_path / "test.db"))
