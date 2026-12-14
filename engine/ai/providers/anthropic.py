"""Claude via the official Anthropic SDK: streaming, 1-hour prompt cache on the knowledge, image input, effort."""
import base64

import anthropic

from ..base import Usage

# $ per 1M tokens: (input, output, cache read). 1-hour cache writes cost 2x input.
PRICES = {
    "claude-fable-5-2": (8.00, 40.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
# Models that take the server-side refusal fallback (re-runs a declined request on another model in the same call).
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}


# Advisor tool (beta): a stronger model the answering model may consult once before writing. Valid pairs only
# (an invalid pair is a 400); advice comes back encrypted and is not part of the answer text.
ADVISOR_BETA, ADVISOR_MODEL = "advisor-tool-2026-03-01", "claude-fable-5-2"
ADVISOR_OK_FOR = {"claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5"}
ADVISOR_NUDGE = "\n\n(Before you write, consult the advisor once about the best structure and what matters most.)"


def advisor_for(model):
    """The advisor model to pair with `model`, or None when there is no valid, useful pairing."""
    return ADVISOR_MODEL if model in ADVISOR_OK_FOR else None


class AnthropicProvider:
    def __init__(self, api_key, model, effort):
        self.client = anthropic.Anthropic(api_key=api_key or None, timeout=120.0, max_retries=2)
        self.model, self.effort = model or "claude-opus-5-5", effort or None
        self.advisor = advisor_for(self.model)

    @staticmethod
    def _stream_after_consult(stream, on_delta, state):
        """Text written before the advisor's result is planning: hold it back; stream what follows live.
        state: {"consulted", "streamed"}, kept across pause_turn continuations."""
        for event in stream:
            kind = getattr(event, "type", "")
            if kind == "content_block_start" and getattr(event.content_block, "type", "") == "advisor_tool_result":
                state["consulted"] = True
            elif kind == "content_block_delta" and state["consulted"] and on_delta:
                text = getattr(event.delta, "text", None)
                if text:
                    state["streamed"] = True
                    on_delta(text)

    def ask(self, system, user, images=None, on_delta=None, max_tokens=16000, advise=False):
        """advise=True lets the model consult the advisor (slower; used for studying and meeting summaries)."""
        advise = advise and self.advisor is not None
        if advise:
            user += ADVISOR_NUDGE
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
        betas, extra = [], {}
        if self.model in FALLBACK_MODELS:
            betas.append("server-side-fallback-2026-07-01")
            extra["fallbacks"] = "default"
        if advise:
            betas.append(ADVISOR_BETA)
            params["tools"] = [{"type": "advisor_20260301", "name": "advisor", "model": self.advisor, "max_uses": 1}]
        stream_cm = (self.client.beta.messages.stream(betas=betas, **extra, **params) if betas
                     else self.client.messages.stream(**params))
        msg, earlier, state = None, [], {"consulted": False, "streamed": False}
        for _ in range(4):  # a server-side tool (the advisor) may pause the turn: continue it
            with stream_cm as stream:
                if advise:
                    self._stream_after_consult(stream, on_delta, state)
                else:
                    for text in stream.text_stream:
                        on_delta and on_delta(text)
                msg = stream.get_final_message()
            if msg.stop_reason != "pause_turn":
                break
            earlier.append(msg.usage)
            params["messages"] = params["messages"] + [
                {"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in msg.content]}]
            stream_cm = self.client.beta.messages.stream(betas=betas, **extra, **params)
        if msg.stop_reason == "pause_turn":
            raise RuntimeError("The AI did not finish (the advisor kept pausing); please try again.")
        if msg.stop_reason == "refusal":
            cat = getattr(getattr(msg, "stop_details", None), "category", None)
            raise RuntimeError(f"Claude declined this request ({cat or 'refusal'}).")
        blocks = list(msg.content)
        consulted = [i for i, b in enumerate(blocks) if b.type == "advisor_tool_result"]
        if consulted:  # anything written before consulting the advisor is planning, not the answer
            blocks = blocks[consulted[-1] + 1:]
        text = "".join(b.text for b in blocks if b.type == "text").strip()
        if advise and on_delta and text and not state["streamed"]:
            on_delta(text)  # the model answered without consulting: deliver it now
        u = msg.usage
        all_usage = earlier + [u]  # every continuation is billed
        usage = Usage(sum(x.input_tokens for x in all_usage), sum(x.output_tokens for x in all_usage),
                      sum(x.cache_read_input_tokens or 0 for x in all_usage),
                      sum(x.cache_creation_input_tokens or 0 for x in all_usage))
        if msg.stop_reason == "max_tokens":
            usage.extra = {**(usage.extra or {}), "truncated": True}
        price = PRICES.get(self.model)
        if price:
            p_in, p_out, p_read = price
            usage.cost_usd = (usage.input_tokens * p_in + usage.output_tokens * p_out
                              + usage.cache_read_tokens * p_read + usage.cache_write_tokens * p_in * 2) / 1e6
        return text, usage
