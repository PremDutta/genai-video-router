"""Run: python3 -m unittest -v"""
import unittest

from router import Request, route, resolve, load_catalog, fake_providers, classify, ProviderError

catalog = load_catalog()


class ResolverTests(unittest.TestCase):
    def test_auto_picks_cheapest_capable(self):
        res = resolve(Request(duration_s=5, plan="creator"), catalog)
        self.assertEqual(res.candidates[0].endpoint_id, "wan-gpu-primary")

    def test_lip_sync_filters_to_omni(self):
        res = resolve(Request(duration_s=8, needs_lip_sync=True), catalog)
        self.assertEqual({c.model_id for c in res.candidates}, {"kling-omni"})

    def test_plan_gating(self):
        res = resolve(Request(duration_s=5, plan="creator"), catalog)
        self.assertNotIn("veo-3", {c.model_id for c in res.candidates})

    def test_endpoint_limit_excludes_aggregator_for_long_clip(self):
        res = resolve(Request(duration_s=8, model_id="kling-v3"), catalog)
        self.assertEqual([c.endpoint_id for c in res.candidates], ["kling-official"])

    def test_every_exclusion_has_a_reason(self):
        res = resolve(Request(duration_s=10, plan="free", needs_lip_sync=True), catalog)
        self.assertEqual(res.candidates, [])
        self.assertTrue(all(reason for _, _, reason in res.excluded))


class RunnerTests(unittest.TestCase):
    def test_retryable_error_falls_through(self):
        req = Request(duration_s=8, model_id="kling-omni")
        _, result = route(req, catalog, fake_providers({"kling-omni-official": "outage"}))
        self.assertTrue(result.ok)
        self.assertEqual(result.served_by, "kling-omni-aggregator")

    def test_user_pays_quoted_price_on_failover(self):
        req = Request(duration_s=8, model_id="kling-omni")
        _, result = route(req, catalog, fake_providers({"kling-omni-official": "outage"}))
        self.assertEqual(result.billed_usd, 1.44)       # quoted price
        self.assertEqual(result.vendor_cost_usd, 1.68)  # backup cost us more

    def test_permanent_error_stops_and_bills_nothing(self):
        req = Request(duration_s=8, model_id="kling-omni")
        _, result = route(req, catalog, fake_providers({"kling-omni-official": "content_policy"}))
        self.assertFalse(result.ok)
        self.assertEqual(len(result.attempts), 1)
        self.assertEqual(result.billed_usd, 0)

    def test_all_down_fails_cleanly(self):
        req = Request(duration_s=8, model_id="kling-omni")
        script = {"kling-omni-official": "timeout", "kling-omni-aggregator": "rate_limit"}
        _, result = route(req, catalog, fake_providers(script))
        self.assertFalse(result.ok)
        self.assertEqual(len(result.attempts), 2)

    def test_classification(self):
        self.assertEqual(classify(ProviderError(503, "")), "retryable")
        self.assertEqual(classify(ProviderError(429, "")), "retryable")
        self.assertEqual(classify(ProviderError("timeout", "")), "retryable")
        self.assertEqual(classify(ProviderError(400, "")), "permanent")
        self.assertEqual(classify(ProviderError(451, "")), "permanent")


if __name__ == "__main__":
    unittest.main()
