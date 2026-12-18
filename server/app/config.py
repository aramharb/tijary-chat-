"""Server settings, read from the environment only. No secret has a default."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from .providers import CATALOG, Route, embed_order, embed_route, llm_routes

ROOT = Path(__file__).resolve().parents[2]

# Fixed on the server: clients can never pick the model (a paid model could be
# billed to our key otherwise). The free models of each provider are listed in
# providers.py; LLM_MODEL, if set, is tried first on OpenRouter.
DEFAULT_MODEL = ""
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip() in {"1", "true", "yes"}


@dataclass(frozen=True)
class Config:
    openrouter_api_key: str = field(default="", repr=False)
    model: str = DEFAULT_MODEL
    llm_routes: tuple[Route, ...] = ()
    embed_order: tuple[str, ...] = ("local", "hash")
    embed_routes: tuple[Route, ...] = ()
    temperature: float = 0.2
    max_tokens: int = 1200
    llm_timeout_s: int = 45  # longest wait for the next piece of an answer
    max_concurrent_per_model: int = 1  # questions answered by one model at once
    fake_llm: bool = False
    fake_embed: bool = False
    laws_path: Path = ROOT / "data" / "laws.json"
    cache_dir: Path = ROOT / "server" / "cache"
    top_k: int = 3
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
        legacy_model = os.environ.get("LLM_MODEL", "").strip()
        order = tuple(embed_order())
        cfg = Config(
            openrouter_api_key=os.environ.get("OPENROUTER_API_KEY", "").strip(),
            model=legacy_model,
            llm_routes=tuple(llm_routes(legacy_model=legacy_model)),
            embed_order=order,
            embed_routes=tuple(r for r in (embed_route(n) for n in order) if r),
            max_concurrent_per_model=max(1, int(os.environ.get("LLM_MAX_PER_MODEL", "1"))),
            fake_llm=_flag("FAKE_LLM"),
            fake_embed=_flag("FAKE_EMBED"),
            rate_per_minute=int(os.environ.get("RATE_PER_MINUTE", "10")),
            rate_per_day=int(os.environ.get("RATE_PER_DAY", "200")),
            allowed_origins=origins,
        )
        cfg.check()
        return cfg

    def routes(self) -> list[Route]:
        """The chat routes. A Config built by hand with only an OpenRouter key
        gets OpenRouter's free models."""
        if self.llm_routes:
            return list(self.llm_routes)
        if self.openrouter_api_key:
            return llm_routes({"OPENROUTER_API_KEY": self.openrouter_api_key}, legacy_model=self.model)
        return []

    def check(self) -> None:
        if not self.fake_llm and not self.routes():
            keys = ", ".join(spec.key_env for spec in CATALOG.values())
            raise SystemExit(
                f"No AI provider key is set. Set at least one of {keys} in the "
                "server's environment (never in the code), or run with FAKE_LLM=1."
            )
