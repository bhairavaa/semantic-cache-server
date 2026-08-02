from app.adapters.llm.base import LLMProvider
from app.config import Settings


def get_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "mock":
        from app.adapters.llm.mock_llm import MockLLMProvider

        return MockLLMProvider(settings.mock_llm_latency_ms, settings.mock_llm_fail_times)
    if settings.llm_provider == "anthropic":
        from app.adapters.llm.anthropic_llm import AnthropicLLMProvider

        return AnthropicLLMProvider(settings.anthropic_api_key, settings.anthropic_model)
    if settings.llm_provider == "openai":
        from app.adapters.llm.openai_llm import OpenAILLMProvider

        return OpenAILLMProvider(
            settings.openai_api_key, settings.openai_llm_model, settings.openai_base_url
        )
    raise ValueError(f"Unknown LLM_PROVIDER={settings.llm_provider}")
