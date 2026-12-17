"""Server settings, read from the environment only. No secret has a default."""
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Fixed on the server: clients can never pick the model (a paid model could be
# billed to our key otherwise).
DEFAULT_MODEL = "nvidia/nemotron-3-nano-30b-a3b:free"
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip() in {"1", "true", "yes"}


@dataclass(frozen=True)
class Config:
    openrouter_api_key: str = ""
    model: str = DEFAULT_MODEL
    temperature: float = 0.2
    max_tokens: int = 1200
    llm_timeout_s: int = 60
    fake_llm: bool = False
    fake_embed: bool = False
    laws_path: Path = ROOT / "data" / "laws.json"
    cache_dir: Path = ROOT / "server" / "cache"
    top_k: int = 5
    max_question_chars: int = 1000
    max_history_turns: int = 6
    rate_per_minute: int = 10
    rate_per_day: int = 200
    allowed_origins: tuple[str, ...] = field(default_factory=tuple)

    @staticmethod
    def from_env() -> "Config":
        origins = tuple(
            o.strip()
            for o in os.environ.get("ALLOWED_ORIGINS", "").split(",")
            if o.strip()
        )
        cfg = Config(
            openrouter_api_key=os.environ.get("OPENROUTER_API_KEY", "").strip(),
            model=os.environ.get("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
            fake_llm=_flag("FAKE_LLM"),
            fake_embed=_flag("FAKE_EMBED"),
            rate_per_minute=int(os.environ.get("RATE_PER_MINUTE", "10")),
            rate_per_day=int(os.environ.get("RATE_PER_DAY", "200")),
            allowed_origins=origins,
        )
        cfg.check()
        return cfg

    def check(self) -> None:
        if not self.fake_llm and not self.openrouter_api_key:
            raise SystemExit(
                "OPENROUTER_API_KEY is not set. Set it in the server's environment "
                "(never in the code), or run with FAKE_LLM=1."
            )
