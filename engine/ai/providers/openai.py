"""OpenAI (GPT / Codex models) via the official OpenAI SDK, Responses API: streaming, reasoning effort, image input.
OpenAI caches long identical prompt prefixes automatically; prompt_cache_key keeps one session on the same cache."""
import base64
import hashlib

import openai

from ..base import Usage


class OpenAIProvider:
    def __init__(self, api_key, model, effort):
        self.client = openai.OpenAI(api_key=api_key or None, timeout=120.0, max_retries=2)
        self.model, self.effort = model or "gpt-6.1-sol", effort or None

    def ask(self, system, user, images=None, on_delta=None, max_tokens=16000, advise=False):
        content = [{"type": "input_text", "text": user}] + [
            {"type": "input_image", "image_url": f"data:{mt};base64," + base64.b64encode(data).decode()}
            for data, mt in images or []]
        params = dict(model=self.model, instructions=system, max_output_tokens=max_tokens,
                      input=[{"role": "user", "content": content}],
                      prompt_cache_key="meeting-copilot-" + hashlib.sha1(system.encode()).hexdigest()[:16])
        if self.effort:
            params["reasoning"] = {"effort": self.effort}
        with self.client.responses.stream(**params) as stream:
            for event in stream:
                if event.type == "response.output_text.delta":
                    on_delta and on_delta(event.delta)
            resp = stream.get_final_response()
        u = resp.usage
        cached = (u.input_tokens_details.cached_tokens or 0) if u and u.input_tokens_details else 0
        usage = Usage(input_tokens=(u.input_tokens - cached) if u else 0,
                      output_tokens=u.output_tokens if u else 0, cache_read_tokens=cached)
        return (resp.output_text or "").strip(), usage
