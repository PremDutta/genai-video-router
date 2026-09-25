"""Fake provider adapters, so the router runs with no API keys.

In production each adapter wraps one vendor's API (auth, request shape,
polling for the finished video). Here, a script decides what each endpoint does:
  "ok" | "timeout" | "rate_limit" | "outage" | "content_policy" | "bad_input"
"""
from .runner import ProviderError

_FAILURES = {
    "timeout": ("timeout", "provider did not respond in time"),
    "rate_limit": (429, "rate limited"),
    "outage": (503, "service unavailable"),
    "content_policy": (451, "blocked by content policy"),
    "bad_input": (400, "invalid prompt"),
}


class FakeProvider:
    def __init__(self, name, script=None):
        self.name = name
        self.script = script or {}   # endpoint_id -> behaviour; default "ok"

    def generate(self, req, cand):
        behaviour = self.script.get(cand.endpoint_id, "ok")
        if behaviour != "ok":
            status, msg = _FAILURES[behaviour]
            raise ProviderError(status, msg)
        return f"https://cdn.example.com/{cand.endpoint_id}/{req.duration_s}s.mp4"


def fake_providers(script=None):
    script = script or {}
    names = ["selfhost", "kling", "aggregator", "seedance", "veo"]
    return {n: FakeProvider(n, script) for n in names}
