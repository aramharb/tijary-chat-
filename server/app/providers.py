"""Free AI providers the server can use, in the default order of the fallback chain.

Every provider here speaks the OpenAI chat-completions protocol, so one client
serves them all. A provider is used only when its key is set in the server's
environment; keys never live in the code or in the app.

Free tiers checked in December 2026 (they change often, so every model list can
be replaced with an environment variable, see README):

- OpenRouter: ":free" models, 20 requests/min and 50/day per key without credits.
  "openrouter/free" is OpenRouter's own router to any free model that fits.
- Groq: gpt-oss-120b and Llama 3.3 70B at about 1,000 requests/day, Allam 2 7B
  (an Arabic model) at about 7,000/day. No training on prompts.
- Cerebras: gpt-oss-120b, Qwen 3 235B, Llama 3.3 70B, 30 requests/min and
  1M tokens/day. No training on prompts.
- Google AI Studio (Gemini): free tier with low daily limits; prompts on the free
  tier may be used by Google to improve its products outside the EU/UK.
- Mistral: free "Experiment" tier, 1 request/s; needs phone verification and
  opting in to training on prompts.

Embeddings: the local multilingual model stays first (free, offline). Remote
fallbacks: Gemini "gemini-embedding-001" and OpenRouter's free Nemotron embed
model. A character 3-gram index is always last, so search never stops.
"""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    base_url: str
    key_env: str
    models: tuple[str, ...]
    embed_models: tuple[str, ...] = ()
    headers: tuple[tuple[str, str], ...] = ()


CATALOG: dict[str, ProviderSpec] = {
    "openrouter": ProviderSpec(
        name="openrouter",
        base_url="https://openrouter.ai/api/v1",
        key_env="OPENROUTER_API_KEY",
        models=(
            "openai/gpt-oss-120b:free",
            "nvidia/nemotron-3-ultra-550b-a55b:free",
            "z-ai/glm-5.3:free",
            "openrouter/free",
        ),
        embed_models=("nvidia/nemotron-3.5-embed-1b:free",),
        headers=(("X-Title", "tijary-chat"),),
    ),
    "groq": ProviderSpec(
        name="groq",
        base_url="https://api.groq.com/openai/v1",
        key_env="GROQ_API_KEY",
        models=("openai/gpt-oss-120b", "llama-3.3-70b-versatile", "allam-2-7b"),
    ),
    "cerebras": ProviderSpec(
        name="cerebras",
        base_url="https://api.cerebras.ai/v1",
        key_env="CEREBRAS_API_KEY",
        models=("gpt-oss-120b", "qwen-3-235b-a22b-instruct-2507", "llama-3.3-70b"),
    ),
    "gemini": ProviderSpec(
        name="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        key_env="GEMINI_API_KEY",
        models=("gemini-flash-latest", "gemini-flash-lite-latest"),
        embed_models=("gemini-embedding-001",),
    ),
    "mistral": ProviderSpec(
        name="mistral",
        base_url="https://api.mistral.ai/v1",
        key_env="MISTRAL_API_KEY",
        models=("mistral-small-latest",),
    ),
}

DEFAULT_LLM_ORDER = ("openrouter", "groq", "cerebras", "gemini", "mistral")
# "local" = sentence-transformers on this machine, "hash" = offline 3-gram index.
DEFAULT_EMBED_ORDER = ("local", "gemini", "openrouter", "hash")


@dataclass(frozen=True)
class Route:
    """One provider + model the chain can try. The key stays out of repr."""

    provider: str
    base_url: str
    model: str
    api_key: str
    headers: tuple[tuple[str, str], ...] = ()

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
    """The ordered chat routes for which a key is set.

    LLM_PROVIDERS picks and orders providers; <NAME>_MODELS replaces a
    provider's model list. LLM_MODEL (older setting) goes first for OpenRouter.
    """
    env = os.environ if env is None else env
    order = _csv(_env(env, "LLM_PROVIDERS")) or list(DEFAULT_LLM_ORDER)
    routes: list[Route] = []
    for name in order:
        spec = CATALOG.get(name)
        if spec is None:
            continue
        key = _env(env, spec.key_env)
        if not key:
            continue
        models = _csv(_env(env, f"{name.upper()}_MODELS")) or list(spec.models)
        if name == "openrouter" and legacy_model and legacy_model not in models:
            models.insert(0, legacy_model)
        routes.extend(Route(name, spec.base_url, m, key, spec.headers) for m in models)
    return routes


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
