"""Five scenarios that show every routing behaviour. Run: python3 demo.py"""
from router import Request, route, fake_providers, load_catalog

catalog = load_catalog()

SCENARIOS = [
    ("1. Happy path: auto mode picks the cheapest capable model",
     Request(duration_s=5, plan="creator"), {}),

    ("2. Hard constraint: scene needs lip-sync, only Kling Omni qualifies",
     Request(duration_s=8, plan="creator", needs_lip_sync=True), {}),

    ("3. Failover: primary is down, backup serves it, user never notices",
     Request(duration_s=8, plan="creator", model_id="kling-omni"),
     {"kling-omni-official": "outage"}),

    ("4. Permanent error: content policy block, stop instead of burning money",
     Request(duration_s=8, plan="creator", model_id="kling-omni"),
     {"kling-omni-official": "content_policy"}),

    ("5. Free plan: only the self-hosted model is allowed",
     Request(duration_s=5, plan="free"), {}),

    ("6. No model qualifies: free user wants audio -> this is an upgrade prompt",
     Request(duration_s=5, plan="free", needs_audio=True), {}),
]

for title, req, script in SCENARIOS:
    print("=" * 72)
    print(title)
    resolution, result = route(req, catalog, fake_providers(script))

    for model_id, ep, reason in resolution.excluded:
        print(f"   excluded  {model_id:<18} {ep:<22} {reason}")
    order = " -> ".join(f"{c.endpoint_id} (${c.est_cost_usd})" for c in resolution.candidates)
    print(f"   try order {order or '(none)'}")
    for a in result.attempts:
        print(f"   attempt   {a.endpoint_id:<22} {a.outcome} {a.detail}")
    if result.ok:
        absorbed = round(result.vendor_cost_usd - result.billed_usd, 4)
        note = f", we absorbed ${absorbed}" if absorbed > 0 else ""
        print(f"   RESULT    served by {result.served_by}, user billed ${result.billed_usd}{note}")
    else:
        print(f"   RESULT    failed: {result.error} (billed $0)")
