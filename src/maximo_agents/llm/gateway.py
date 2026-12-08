"""Gateway de LLM: cria o modelo de chat (LangChain) a partir da configuração.

O resto do código só conhece ``BaseChatModel`` (``invoke``, ``bind_tools``); trocar de
LLM é trocar ``LLM_PROVIDER``/``LLM_MODEL`` no ``.env``. Provedores novos (Azure OpenAI,
Bedrock, Vertex, watsonx) entram como mais um ramo em ``_BUILDERS``.

Uso:
    from maximo_agents.llm.gateway import create_chat_model
    model = create_chat_model()
"""

from collections.abc import Callable
from dataclasses import dataclass

from langchain_core.language_models import BaseChatModel
from pydantic import SecretStr

from maximo_agents.config.settings import Settings, get_settings

DEFAULT_OLLAMA_URL = "http://localhost:11434"


class LLMConfigError(ValueError):
    """Configuração de LLM inválida. A mensagem nunca contém segredos."""


@dataclass(frozen=True)
class LLMConfig:
    """LLM de um cliente (cadastro do banco) ou do .env (desenvolvimento)."""

    provider: str
    model: str
    api_key: SecretStr = SecretStr("")
    base_url: str = ""
    temperature: float | None = None
    max_tokens: int = 4096
    timeout_seconds: float = 120.0
    # Onde a chave deveria estar, para a mensagem de erro (nunca o valor).
    key_source: str = "ANTHROPIC_API_KEY no .env"

    @classmethod
    def from_settings(cls, settings: Settings) -> "LLMConfig":
        return cls(
            provider=settings.llm_provider,
            model=settings.llm_model,
            api_key=settings.anthropic_api_key,
            base_url=settings.llm_base_url,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
            timeout_seconds=settings.llm_timeout_seconds,
        )


def _anthropic(config: LLMConfig) -> BaseChatModel:
    from langchain_anthropic import ChatAnthropic

    if not config.api_key.get_secret_value():
        raise LLMConfigError(f"Preencha {config.key_source} para LLM_PROVIDER=anthropic.")
    optional = {}
    if config.temperature is not None:
        optional["temperature"] = config.temperature
    return ChatAnthropic(
        model=config.model,
        api_key=config.api_key,
        max_tokens=config.max_tokens,
        timeout=config.timeout_seconds,
        max_retries=2,
        **optional,
    )


def _ollama(config: LLMConfig) -> BaseChatModel:
    from langchain_ollama import ChatOllama

    return ChatOllama(
        model=config.model,
        base_url=config.base_url or DEFAULT_OLLAMA_URL,
        temperature=config.temperature,
        num_predict=config.max_tokens,
        client_kwargs={"timeout": config.timeout_seconds},
    )


_BUILDERS: dict[str, Callable[[LLMConfig], BaseChatModel]] = {
    "anthropic": _anthropic,
    "ollama": _ollama,
}

PROVIDERS = tuple(_BUILDERS)


def validate_llm(provider: str, model: str) -> str:
    """Provedor normalizado; erro se provedor ou modelo forem inválidos."""
    normalized = provider.strip().lower()
    if normalized not in _BUILDERS:
        raise LLMConfigError(
            f"LLM_PROVIDER inválido: '{provider}'. Use um de: {', '.join(PROVIDERS)}."
        )
    if not model.strip():
        raise LLMConfigError("Preencha LLM_MODEL.")
    return normalized


def create_chat_model(source: Settings | LLMConfig | None = None) -> BaseChatModel:
    """Modelo de chat do provedor configurado (do cliente ou de LLM_PROVIDER/LLM_MODEL)."""
    if source is None:
        source = get_settings()
    config = source if isinstance(source, LLMConfig) else LLMConfig.from_settings(source)
    provider = validate_llm(config.provider, config.model)
    return _BUILDERS[provider](config)
