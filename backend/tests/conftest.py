import pytest

from kairo.config import Settings


@pytest.fixture
def settings(tmp_path):
    s = Settings(data_dir=tmp_path / "var", command_timeout_sec=30)
    s.ensure_dirs()
    return s
