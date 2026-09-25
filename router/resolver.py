"""Step 1 of routing: decide WHICH endpoints may serve a request, and in what order.

Two kinds of rules, applied in this order:
  1. Hard constraints  -> filter. An endpoint that can't do the job is removed.
                          (needs lip-sync, too long, plan doesn't include it)
  2. Soft preferences  -> sort. Among what's left, cheapest first, then priority.

Every exclusion is recorded with a reason, so you can always answer
"why didn't it use Veo?" without reading code.
"""
from dataclasses import dataclass, field


@dataclass
class Request:
    duration_s: int
    plan: str = "creator"
    model_id: str = "auto"      # a specific model the user picked, or "auto"
    needs_lip_sync: bool = False
    needs_audio: bool = False
    resolution: str = "720p"
    prompt: str = ""


@dataclass
class Candidate:
    model_id: str
    endpoint_id: str
    provider: str
    priority: int
    est_cost_usd: float


@dataclass
class Resolution:
    candidates: list = field(default_factory=list)
    excluded: list = field(default_factory=list)  # (model_id, endpoint_id or "*", reason)


def _model_blockers(model, req, catalog):
    """Hard constraints at model level. Returns a reason string, or None if allowed."""
    caps = model.capabilities
    if catalog.plan_rank(req.plan) < catalog.plan_rank(model.min_plan):
        return f"needs '{model.min_plan}' plan, user is on '{req.plan}'"
    if req.needs_lip_sync and not caps["lip_sync"]:
        return "no lip-sync"
    if req.needs_audio and not caps["native_audio"]:
        return "no native audio"
    if req.duration_s > caps["max_duration_s"]:
        return f"max {caps['max_duration_s']}s, asked {req.duration_s}s"
    if req.resolution not in caps["resolutions"]:
        return f"no {req.resolution}"
    return None


def _endpoint_blockers(endpoint, req):
    """Hard constraints at endpoint level (e.g. an aggregator that caps duration)."""
    cap = endpoint.limits.get("max_duration_s")
    if cap is not None and req.duration_s > cap:
        return f"endpoint caps at {cap}s"
    return None


def resolve(req, catalog):
    out = Resolution()
    models = catalog.models if req.model_id == "auto" else [catalog.model(req.model_id)]

    for model in models:
        reason = _model_blockers(model, req, catalog)
        if reason:
            out.excluded.append((model.id, "*", reason))
            continue
        for ep in model.endpoints:
            reason = _endpoint_blockers(ep, req)
            if reason:
                out.excluded.append((model.id, ep.id, reason))
                continue
            out.candidates.append(Candidate(
                model_id=model.id,
                endpoint_id=ep.id,
                provider=ep.provider,
                priority=ep.priority,
                est_cost_usd=round(ep.cost_per_second_usd * req.duration_s, 4),
            ))

    if req.model_id == "auto":
        # Soft preference: cheapest capable option first.
        out.candidates.sort(key=lambda c: (c.est_cost_usd, c.priority))
    else:
        # User chose a model: respect the catalog's fallback order.
        out.candidates.sort(key=lambda c: c.priority)
    return out
