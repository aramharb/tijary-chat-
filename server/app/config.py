"""Server settings, read from the environment only. No secret has a default."""
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .providers import CATALOG, Route, embed_order, embed_route, llm_routes, reword_routes

ROOT = Path(__file__).resolve().parents[2]

# Fixed on the server: clients can never pick the model (a paid model could be
# billed to our key otherwise). The models of each provider are listed in
# providers.py; LLM_MODEL, if set, is tried first on OpenRouter.
DEFAULT_MODEL = ""
# A shorter limit cuts long answers, and a cut answer is thrown away (llm.py).
DEFAULT_MAX_TOKENS = 3000
# Texts a minute sent to build a remote index. Gemini's free tier allows 100 in
# all; the rest is left for questions (see EMBED_LIMIT_PER_MINUTE in retrieval.py).
DEFAULT_EMBED_TEXTS_PER_MINUTE = 90
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip() in {"1", "true", "yes"}


def _positive_int(name: str, default: int) -> int:
    """The setting's value, or the default if it is empty or not a positive number."""
    try:
        value = int(os.environ.get(name, "").strip())
    except ValueError:
        return default
    return value if value > 0 else default


def _limit(name: str, default: int | None) -> int | None:
    """A usage limit: the default if it is not set, and 0 refuses every request. A typing
    mistake stops the server, so that it never removes a limit in silence."""
    text = os.environ.get(name, "").strip()
    if not text:
        return default
    if not text.isdecimal():
        raise SystemExit(f"{name} must be a whole number, 0 or more.")
    return int(text)


def load_env_file(path: Path, env=None) -> None:
    """Adds the KEY=value lines of a .env file to the environment.

    Variables that are already set win, and a missing file is fine. Accepts
    comments, quotes and a leading "export"; no variable expansion.
    """
    env = os.environ if env is None else env
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip().removeprefix("export ")
        name, found, value = line.partition("=")
        name, value = name.strip(), value.strip()
        if not found or not name or name.startswith("#"):
            continue
        if value[:1] in {"'", '"'} and value.find(value[0], 1) > 0:
            value = value[1 : value.find(value[0], 1)]
        else:
            value = re.split(r"(?:^|\s)#", value, maxsplit=1)[0].strip()
        env.setdefault(name, value)


@dataclass(frozen=True)
class Config:
    openrouter_api_key: str = field(default="", repr=False)
    model: str = DEFAULT_MODEL
    llm_routes: tuple[Route, ...] = ()
    reword_routes: tuple[Route, ...] = ()  # rewords questions before the search; empty = off
    embed_order: tuple[str, ...] = ("local", "hash")
    embed_routes: tuple[Route, ...] = ()
    embed_texts_per_minute: int = DEFAULT_EMBED_TEXTS_PER_MINUTE  # building a remote index
    temperature: float = 0.2
    max_tokens: int = DEFAULT_MAX_TOKENS
    llm_timeout_s: int = 45  # longest wait for the next piece of an answer
    # Questions answered by one model at once; None = each model's own number (providers.py).
    max_concurrent_per_model: int | None = None
    fake_llm: bool = False
    fake_embed: bool = False
    preload_local: bool = False
    laws_path: Path = ROOT / "data" / "laws.json"
    cache_dir: Path = ROOT / "server" / "cache"
    top_k: int = 5  # closest articles, always sent whole to the model
    # Their neighbours are added in chat up to these totals.
    max_chat_articles: int = 10
    max_chat_chars: int = 7000
    max_reworded_articles: int = 10  # sent when the question was reworded, without neighbours
    max_question_chars: int = 1000
    max_history_turns: int = 6
    # Limits, None = no limit. Chat, per device; then per internet address and for everyone.
    rate_per_minute: int | None = 10
    rate_per_day: int | None = 200
    rate_address_per_minute: int | None = None
    rate_address_per_day: int | None = None
    rate_all_per_day: int | None = None
    rate_address_at_once: int | None = None  # answers being written for one address
    # /api/search and /api/articles use no AI: they share counts of their own, none for everyone.
    search_rate_per_minute: int | None = None
    search_rate_per_day: int | None = None
    search_rate_address_per_minute: int | None = None
    search_rate_address_per_day: int | None = None
    # Which X-Forwarded-For entry the host writes, from the end; 0 = ignore the header.
    forwarded_for_from_end: int = 0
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
            reword_routes=tuple(reword_routes()),
            embed_order=order,
            embed_routes=tuple(r for r in (embed_route(n) for n in order) if r),
            embed_texts_per_minute=_positive_int("EMBED_TEXTS_PER_MINUTE", DEFAULT_EMBED_TEXTS_PER_MINUTE),
            max_tokens=_positive_int("LLM_MAX_TOKENS", DEFAULT_MAX_TOKENS),
            max_concurrent_per_model=_positive_int("LLM_MAX_PER_MODEL", 0) or None,
            fake_llm=_flag("FAKE_LLM"),
            fake_embed=_flag("FAKE_EMBED"),
            preload_local=_flag("PRELOAD_LOCAL"),
            rate_per_minute=_limit("RATE_PER_MINUTE", 10),
            rate_per_day=_limit("RATE_PER_DAY", 200),
            rate_address_per_minute=_limit("RATE_ADDRESS_PER_MINUTE", None),
            rate_address_per_day=_limit("RATE_ADDRESS_PER_DAY", None),
            rate_all_per_day=_limit("RATE_ALL_PER_DAY", None),
            rate_address_at_once=_limit("RATE_ADDRESS_AT_ONCE", None),
            search_rate_per_minute=_limit("SEARCH_RATE_PER_MINUTE", None),
            search_rate_per_day=_limit("SEARCH_RATE_PER_DAY", None),
            search_rate_address_per_minute=_limit("SEARCH_RATE_ADDRESS_PER_MINUTE", None),
            search_rate_address_per_day=_limit("SEARCH_RATE_ADDRESS_PER_DAY", None),
            forwarded_for_from_end=_limit("FORWARDED_FOR_FROM_END", 0),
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
                "server's environment or in server/.env (never in the code), or run with FAKE_LLM=1."
            )
