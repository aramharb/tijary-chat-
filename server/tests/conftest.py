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


class CiteAll:
    """An AI that cites every article it receives, so the sources of the answer
    are the articles the server sent."""

    label = "cite-all"

    def __init__(self):
        self.prompts = []

    def stream(self, messages):
        self.prompts.append(messages[-1]["content"])
        for line in self.prompts[-1].splitlines():
            if line.startswith("صيغة الاستشهاد: "):
                yield line.removeprefix("صيغة الاستشهاد: ") + "\n"


@pytest.fixture
def citing_client(cfg):
    return create_app(cfg, llm=CiteAll()).test_client()
