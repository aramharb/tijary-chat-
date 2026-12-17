import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Config  # noqa: E402
from app.main import create_app  # noqa: E402

FAKE_KEY = "test-key-not-real-0000"


@pytest.fixture
def cfg(tmp_path):
    return Config(fake_llm=True, fake_embed=True, cache_dir=tmp_path, rate_per_minute=5)


@pytest.fixture
def client(cfg):
    return create_app(cfg).test_client()
