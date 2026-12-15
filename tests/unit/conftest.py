import pytest


@pytest.fixture(autouse=True)
def _private_data_dir(tmp_path, monkeypatch):
    """Engines made in tests save sessions and caches under a temp folder, never the user's real data."""
    monkeypatch.setenv("MEETING_COPILOT_DATA", str(tmp_path / "data"))
