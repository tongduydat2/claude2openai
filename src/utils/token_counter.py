import logging

logger = logging.getLogger(__name__)

MODEL_CONTEXT_LIMITS = {
    "gpt-4o": 128000,
    "gpt-4o-mini": 128000,
    "gpt-4-turbo": 128000,
    "gpt-3.5-turbo": 16385,
}

MODEL_MAX_OUTPUT_LIMITS = {
    "gpt-4o": 16384,
    "gpt-4o-mini": 16384,
    "gpt-4-turbo": 4096,
    "gpt-3.5-turbo": 4096,
}

DEFAULT_CONTEXT_LIMIT = 128000
DEFAULT_MAX_OUTPUT_LIMIT = 16384

def estimate_tokens_from_messages(messages, system=None) -> int:
    """
    Roughly estimate the number of tokens based on characters (1 token ~= 4 chars).
    """
    total_chars = 0

    # Count system message characters
    if system:
        if isinstance(system, str):
            total_chars += len(system)
        elif isinstance(system, list):
            for block in system:
                if hasattr(block, "text") and block.text:
                    total_chars += len(block.text)
                elif isinstance(block, dict) and block.get("text"):
                    total_chars += len(block.get("text", ""))

    # Count message characters
    if messages:
        for msg in messages:
            content = getattr(msg, "content", None) or (isinstance(msg, dict) and msg.get("content"))
            if content is None:
                continue
            elif isinstance(content, str):
                total_chars += len(content)
            elif isinstance(content, list):
                for block in content:
                    if hasattr(block, "text") and block.text is not None:
                        total_chars += len(block.text)
                    elif isinstance(block, dict) and block.get("text"):
                        total_chars += len(block.get("text", ""))

    # Rough estimation: 4 characters per token
    return max(1, total_chars // 4)

def calculate_dynamic_max_tokens(
    requested_max_tokens: int,
    estimated_input_tokens: int,
    openai_model: str,
    config,
) -> int:
    """
    Calculate the actual max_tokens to use based on dynamic limits or static configuration.
    Raises ValueError if the input tokens exceed the context limit.
    """
    min_limit = config.min_tokens_limit
    max_limit = config.max_tokens_limit

    if not getattr(config, "dynamic_token_limits", False):
        # Static mode (legacy behavior with clamp)
        if requested_max_tokens is None:
            return max_limit
        return min(max(requested_max_tokens, min_limit), max_limit)

    # Dynamic mode
    context_window = MODEL_CONTEXT_LIMITS.get(openai_model, DEFAULT_CONTEXT_LIMIT)
    model_max_output = MODEL_MAX_OUTPUT_LIMITS.get(openai_model, DEFAULT_MAX_OUTPUT_LIMIT)
    safety_margin = getattr(config, "safety_margin_tokens", 2000)

    available_output_tokens = context_window - estimated_input_tokens - safety_margin

    if available_output_tokens <= 0:
        raise ValueError(
            f"Input too long. Estimated input tokens: {estimated_input_tokens}, "
            f"Context window: {context_window}, Safety margin: {safety_margin}."
        )

    # Request max tokens falls back to model's max output if not provided
    if requested_max_tokens is None:
        requested_max_tokens = model_max_output

    dynamic_max = min(
        model_max_output,
        available_output_tokens,
        max_limit,
        requested_max_tokens
    )

    actual_max_tokens = max(min_limit, dynamic_max)
    
    logger.debug(
        f"Dynamic max tokens calculated: {actual_max_tokens} "
        f"(Input est: {estimated_input_tokens}, Avail: {available_output_tokens})"
    )
    
    return actual_max_tokens
