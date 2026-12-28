"""AI providers the server can use, in the default order of the fallback chain.

Every provider here speaks the OpenAI chat-completions protocol, so one client
serves them all. A provider is used only when its key is set in the server's
environment; keys never live in the code or in the app.

Gemini's two Flash-Lite models answer first: on the questions of
data/eval/dev-answers.json they stay close to the article text, while gpt-oss-120b
added or mixed rules. The chain then tries the biggest free models and goes down to
7B parameters at least (sizes are total parameters; mixture-of-experts models use fewer per
word). Models whose size is not published (Gemini Flash) sit after the 120B
ones. Paid providers always come after every free one.

Free tiers checked in December 2026 (they change often, so every model list can
be replaced with an environment variable, see README):

- OpenRouter: ":free" models, 20 requests/min and 50/day per key without credits.
  "openrouter/free" is left out: it can pick models smaller than 7B.
- Groq: gpt-oss-120b (100 requests/day, 8,000 tokens/min and 200,000 tokens/day, so
  1 question a minute and about 30 a day), Qwen 3.8 27B and Allam 2 7B (an Arabic model). No training on prompts.
- Cerebras: gpt-oss-120b and Qwen 3.8 27B. No training on prompts.
- Google AI Studio (Gemini): 500 requests/day for each Flash-Lite; prompts on the free
  tier may be used by Google to improve its products outside the EU/UK.
  gemini-flash-latest is sometimes slow or down; the chain then skips it.
- Mistral: free "Experiment" tier, 1 request/s; needs phone verification and
  opting in to training on prompts.

Paid, tried in this order and only when every free route has failed or is
resting (they fail without credits or billing, and the chain moves on):

- Hugging Face Inference Providers: gpt-oss-120b. The model id has no provider
  suffix, so Hugging Face picks one of the providers that serve it.
- Meta: Muse Spark.
- xAI: Grok (not to be confused with Groq above).

Embeddings: Gemini "gemini-embedding-001" first (100 texts/min on the free tier,
where Google may use the texts to improve its products), then the local
multilingual model (free, offline), OpenRouter's free Nemotron embed model, and a
character 3-gram index that is always last, so search never stops.
"""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    id: str
    params_b: float | None  # total parameters in billions; None if not published
    sort_b: float | None = None  # where to place a model of unpublished size
    max_concurrent: int = 1  # answers at the same time before the next model is used

    @property
    def rank(self) -> float:
        return self.params_b if self.params_b is not None else (self.sort_b or 0.0)


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    base_url: str
    key_env: str
    models: tuple[Model, ...]
    embed_models: tuple[str, ...] = ()
    headers: tuple[tuple[str, str], ...] = ()
    paid: bool = False  # costs money: only after every free route


CATALOG: dict[str, ProviderSpec] = {
    "openrouter": ProviderSpec(
        name="openrouter",
        base_url="https://openrouter.ai/api/v1",
        key_env="OPENROUTER_API_KEY",
        models=(
            Model("z-ai/glm-5.3:free", 753),
            Model("nvidia/nemotron-3-ultra-550b-a55b:free", 550),
            Model("google/gemma-4-31b-it:free", 31),
            Model("google/gemma-4-26b-a4b-it:free", 26),
        ),
        embed_models=("nvidia/nemotron-3.5-embed-1b:free",),
        headers=(("X-Title", "tijary-chat"),),
    ),
    "groq": ProviderSpec(
        name="groq",
        base_url="https://api.groq.com/openai/v1",
        key_env="GROQ_API_KEY",
        models=(
            Model("openai/gpt-oss-120b", 117),
            Model("qwen/qwen3.8-27b", 27),
            Model("allam-2-7b", 7),
        ),
    ),
    "cerebras": ProviderSpec(
        name="cerebras",
        base_url="https://api.cerebras.ai/v1",
        key_env="CEREBRAS_API_KEY",
        models=(
            Model("gpt-oss-120b", 117),
            Model("qwen-3.8-27b", 27),
        ),
    ),
    "gemini": ProviderSpec(
        name="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        key_env="GEMINI_API_KEY",
        models=(
            Model("gemini-flash-latest", None, sort_b=60),
            Model("gemini-flash-lite-latest", None, sort_b=50, max_concurrent=4),
            Model("gemini-3.1-flash-lite", None, sort_b=50, max_concurrent=4),
        ),
        embed_models=("gemini-embedding-001",),
    ),
    "mistral": ProviderSpec(
        name="mistral",
        base_url="https://api.mistral.ai/v1",
        key_env="MISTRAL_API_KEY",
        models=(Model("mistral-small-latest", 24),),
    ),
    "huggingface": ProviderSpec(
        name="huggingface",
        base_url="https://router.huggingface.co/v1",
        key_env="HF_TOKEN",
        models=(Model("openai/gpt-oss-120b", 117),),
        paid=True,
    ),
    "meta": ProviderSpec(
        name="meta",
        base_url="https://api.meta.ai/v1",
        key_env="META_API_KEY",
        models=(Model("muse-spark-1.3", None),),
        paid=True,
    ),
    "xai": ProviderSpec(
        name="xai",
        base_url="https://api.x.ai/v1",
        key_env="XAI_API_KEY",
        models=(Model("grok-4.3", None),),
        paid=True,
    ),
}

# The paid providers, always after the free ones and always in this order.
PAID_ORDER = ("huggingface", "meta", "xai")
DEFAULT_LLM_ORDER = ("openrouter", "groq", "cerebras", "gemini", "mistral", *PAID_ORDER)
# Answer before the bigger models unless a setting says otherwise (see llm_routes).
PREFERRED = ("gemini:gemini-flash-lite-latest", "gemini:gemini-3.1-flash-lite")
DEFAULT_MIN_PARAMS_B = 7.0
SIZES_B = {m.id: m.params_b for spec in CATALOG.values() for m in spec.models if m.params_b}
MAX_CONCURRENT = {m.id: m.max_concurrent for spec in CATALOG.values() for m in spec.models}
# "local" = sentence-transformers on this machine, "hash" = offline 3-gram index.
DEFAULT_EMBED_ORDER = ("gemini", "local", "openrouter", "hash")


@dataclass(frozen=True)
class Route:
    """One provider + model the chain can try. The key stays out of repr."""

    provider: str
    base_url: str
    model: str
    api_key: str
    headers: tuple[tuple[str, str], ...] = ()
    paid: bool = False
    max_concurrent: int = 1  # answers at the same time before the next model is used

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}"

    def __repr__(self) -> str:  # never print the key
        return f"Route({self.label})"


def _csv(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def _env(env, name: str) -> str:
    return (env.get(name) or "").strip()


def llm_routes(env=None, legacy_model: str = "") -> list[Route]:
    """The chat routes for which a key is set: PREFERRED, then the other free ones,
    biggest model first, then the paid ones.

    - PREFERRED is only a default: with LLM_ORDER, LLM_PROVIDERS or GEMINI_MODELS
      set, those settings alone decide.
    - LLM_PROVIDERS picks which providers to use (and breaks size ties).
    - <NAME>_MODELS replaces a provider's model list; a model whose size is
      unknown goes after the known ones.
    - LLM_MIN_PARAMS_B (default 7) drops smaller models of known size.
    - LLM_ORDER=providers keeps provider order; any other value (size) is size order.
    - Paid providers come last, in PAID_ORDER, whatever the settings above say.
    - LLM_MODEL (older setting) is tried first, on OpenRouter.
    """
    env = os.environ if env is None else env
    order = _csv(_env(env, "LLM_PROVIDERS")) or list(DEFAULT_LLM_ORDER)
    try:
        min_b = float(_env(env, "LLM_MIN_PARAMS_B") or DEFAULT_MIN_PARAMS_B)
    except ValueError:
        min_b = DEFAULT_MIN_PARAMS_B
    ranked: list[tuple[float, Route]] = []
    for name in order:
        spec = CATALOG.get(name)
        if spec is None:
            continue
        key = _env(env, spec.key_env)
        if not key:
            continue
        custom = _csv(_env(env, f"{name.upper()}_MODELS"))
        models = [Model(m, SIZES_B.get(m)) for m in custom] if custom else list(spec.models)
        for m in models:
            if m.params_b is not None and m.params_b < min_b:
                continue
            parallel = MAX_CONCURRENT.get(m.id, 1)
            route = Route(name, spec.base_url, m.id, key, spec.headers, spec.paid, parallel)
            ranked.append((m.rank, route))
    if _env(env, "LLM_ORDER") != "providers":
        ranked.sort(key=lambda pair: -pair[0])  # stable: provider order breaks ties
    if not any(_env(env, name) for name in ("LLM_ORDER", "LLM_PROVIDERS", "GEMINI_MODELS")):
        first = {label: i for i, label in enumerate(PREFERRED)}
        ranked.sort(key=lambda pair: first.get(pair[1].label, len(first)))
    # Stable too: each paid provider keeps the order of its own models.
    ranked.sort(key=lambda pair: PAID_ORDER.index(pair[1].provider) if pair[1].paid else -1)
    routes = [r for _, r in ranked]
    spec = CATALOG["openrouter"]
    key = _env(env, spec.key_env)
    if legacy_model and key and "openrouter" in order:
        routes = [r for r in routes if r.label != f"openrouter:{legacy_model}"]
        routes.insert(0, Route("openrouter", spec.base_url, legacy_model, key, spec.headers))
    return routes


# Rewords the question before the search (rewording.py): small and fast models, tried in
# this order. Qwen is the fastest and Groq does not train on prompts, but it is limited to
# 100 free requests a day; each Gemini Flash-Lite allows 500 and fails more often. Limits
# are per model: gemini-flash-lite-latest comes last because it is the first to answer, and
# gpt-oss-120b is left out to keep its few requests for the answers.
REWORD_MODELS = (
    ("groq", "qwen/qwen3.8-27b"),
    ("gemini", "gemini-3.1-flash-lite"),
    ("gemini", "gemini-flash-lite-latest"),
)


def reword_routes(env=None) -> list[Route]:
    """The free routes that reword questions, among the providers LLM_PROVIDERS allows.
    None if REWORD_QUESTIONS is 0."""
    env = os.environ if env is None else env
    if _env(env, "REWORD_QUESTIONS").lower() in {"0", "false", "no", "off"}:
        return []
    allowed = _csv(_env(env, "LLM_PROVIDERS")) or list(DEFAULT_LLM_ORDER)
    return [
        Route(name, CATALOG[name].base_url, model, key, CATALOG[name].headers)
        for name, model in REWORD_MODELS
        if name in allowed and (key := _env(env, CATALOG[name].key_env))
    ]


def model_size_b(model: str) -> float | None:
    return SIZES_B.get(model)


def embed_order(env=None) -> list[str]:
    env = os.environ if env is None else env
    order = _csv(_env(env, "EMBED_PROVIDERS")) or list(DEFAULT_EMBED_ORDER)
    if "hash" not in order:
        order.append("hash")  # search must always have an answer
    return order


def embed_route(name: str, env=None) -> Route | None:
    """The remote embedding route for a provider, or None without a key."""
    env = os.environ if env is None else env
    spec = CATALOG.get(name)
    if spec is None or not spec.embed_models:
        return None
    key = _env(env, spec.key_env)
    if not key:
        return None
    model = _env(env, f"{name.upper()}_EMBED_MODEL") or spec.embed_models[0]
    return Route(name, spec.base_url, model, key, spec.headers)
