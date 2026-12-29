import pytest


@pytest.fixture(autouse=True)
def out(tmp_path, monkeypatch):
    monkeypatch.setenv("CALCULATOR_OUTPUT_DIR", str(tmp_path / "out"))
    return tmp_path / "out"
