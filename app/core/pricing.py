"""Static, approximate $/1K-token pricing used only to estimate cost saved by
cache hits on the dashboard. This is an estimate for demo purposes, not a
metered or billed figure."""

PRICING_PER_1K_TOKENS_USD: dict[str, dict[str, float]] = {
    "mock-llm": {"input": 0.0, "output": 0.0},
    "claude-sonnet-5": {"input": 0.003, "output": 0.015},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
}
DEFAULT_PRICING = {"input": 0.001, "output": 0.002}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pricing = PRICING_PER_1K_TOKENS_USD.get(model, DEFAULT_PRICING)
    return (input_tokens / 1000) * pricing["input"] + (output_tokens / 1000) * pricing["output"]
