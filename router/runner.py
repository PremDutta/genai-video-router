"""Step 2 of routing: try candidates in order until one succeeds.

The key product decision lives in classify():
  RETRYABLE  -> the provider is having a bad moment. Try the next candidate.
  PERMANENT  -> the request itself is the problem (bad input, content policy).
                Retrying elsewhere wastes money and time, so stop and tell the user.

Only a successful generation is billed, and the user pays the price they were
quoted (the first candidate). If failover lands on a pricier backup, the business
absorbs the difference; vendor_cost_usd tracks what it actually cost us.
"""
from dataclasses import dataclass, field

RETRYABLE = "retryable"
PERMANENT = "permanent"


class ProviderError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status  # HTTP-style status code, or "timeout"


def classify(err):
    if err.status == "timeout":
        return RETRYABLE
    if err.status == 429:           # rate limited: someone else may have capacity
        return RETRYABLE
    if isinstance(err.status, int) and err.status >= 500:
        return RETRYABLE            # provider outage
    return PERMANENT                # 400 bad input, 403/451 content policy, etc.


@dataclass
class Attempt:
    endpoint_id: str
    outcome: str        # "ok", "retryable", "permanent"
    detail: str = ""


@dataclass
class RunResult:
    ok: bool
    video_url: str = ""
    served_by: str = ""
    billed_usd: float = 0.0       # what the user pays (quoted price)
    vendor_cost_usd: float = 0.0  # what the provider charged us
    attempts: list = field(default_factory=list)
    error: str = ""


def run(req, resolution, providers):
    """providers: dict of provider name -> object with generate(req, candidate) -> url."""
    result = RunResult(ok=False)
    if not resolution.candidates:
        result.error = "No model can serve this request."
        return result

    for cand in resolution.candidates:
        try:
            url = providers[cand.provider].generate(req, cand)
        except ProviderError as err:
            kind = classify(err)
            result.attempts.append(Attempt(cand.endpoint_id, kind, f"{err.status} {err}"))
            if kind == PERMANENT:
                result.error = f"Stopped: {err}"
                return result
            continue
        result.attempts.append(Attempt(cand.endpoint_id, "ok"))
        result.ok = True
        result.video_url = url
        result.served_by = cand.endpoint_id
        result.billed_usd = resolution.candidates[0].est_cost_usd
        result.vendor_cost_usd = cand.est_cost_usd
        return result

    result.error = "All candidates failed with temporary errors."
    return result
