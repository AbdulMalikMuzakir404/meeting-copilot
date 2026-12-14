"""Claude via the official Anthropic SDK: streaming, 1-hour prompt cache on the knowledge, image input, effort."""
import base64

import anthropic

from ..base import Usage

# $ per 1M tokens: (input, output, cache read). 1-hour cache writes cost 2x input.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
# Models that take the server-side refusal fallback (re-runs a declined request on another model in the same call).
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}


class AnthropicProvider:
    def __init__(self, api_key, model, effort):
        self.client = anthropic.Anthropic(api_key=api_key or None, timeout=120.0, max_retries=2)
        self.model, self.effort = model or "claude-opus-5-5", effort or None

    def ask(self, system, user, images=None, on_delta=None, max_tokens=16000):
        content = [{"type": "image", "source": {"type": "base64", "media_type": mt,
                                                "data": base64.standard_b64encode(data).decode()}}
                   for data, mt in images or []] + [{"type": "text", "text": user}]
        params = dict(
            model=self.model, max_tokens=max_tokens,
            # The knowledge is identical for every question of a session: cache it for an hour (meetings are long).
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
            messages=[{"role": "user", "content": content}],
        )
        if self.effort:
            params["output_config"] = {"effort": self.effort}
        if self.model in FALLBACK_MODELS:
            stream_cm = self.client.beta.messages.stream(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params)
        else:
            stream_cm = self.client.messages.stream(**params)
        with stream_cm as stream:
            for text in stream.text_stream:
                on_delta and on_delta(text)
            msg = stream.get_final_message()
        if msg.stop_reason == "refusal":
            cat = getattr(getattr(msg, "stop_details", None), "category", None)
            raise RuntimeError(f"Claude declined this request ({cat or 'refusal'}).")
        text = "".join(b.text for b in msg.content if b.type == "text").strip()
        u = msg.usage
        usage = Usage(u.input_tokens, u.output_tokens, u.cache_read_input_tokens or 0,
                      u.cache_creation_input_tokens or 0)
        price = PRICES.get(self.model)
        if price:
            p_in, p_out, p_read = price
            usage.cost_usd = (usage.input_tokens * p_in + usage.output_tokens * p_out
                              + usage.cache_read_tokens * p_read + usage.cache_write_tokens * p_in * 2) / 1e6
        return text, usage
