"""Token / cost meter for a session (cost stays None when any call is covered by a subscription)."""


class UsageMeter:
    def __init__(self):
        self.totals = {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "cost_usd": 0.0}

    def add(self, u):
        t = self.totals
        t["input_tokens"] += u.input_tokens + u.cache_write_tokens
        t["output_tokens"] += u.output_tokens
        t["cache_read_tokens"] += u.cache_read_tokens
        t["cost_usd"] = None if (u.cost_usd is None or t["cost_usd"] is None) else t["cost_usd"] + u.cost_usd
