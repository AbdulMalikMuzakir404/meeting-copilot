"""The single place that knows every provider. To add one: write ai/providers/<name>.py with a class that has
`ask(...)` (see ai/base.py), then add a branch here and an entry in the app's model list."""


def make_provider(name, api_key, model, effort, claude_path=""):
    if name == "claude_code":
        from .providers.claude_code import ClaudeCodeProvider
        return ClaudeCodeProvider(model, effort, claude_path)
    if name == "anthropic":
        from .providers.anthropic import AnthropicProvider
        return AnthropicProvider(api_key, model, effort)
    if name == "openai":
        from .providers.openai import OpenAIProvider
        return OpenAIProvider(api_key, model, effort)
    raise ValueError(f"unknown provider {name!r} (use 'claude_code', 'anthropic' or 'openai')")
