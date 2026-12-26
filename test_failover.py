import json
import unittest
import httpx2
from openai import OpenAI
from failover import BACKUP, BASE, PRIMARY, compare, simulate


class RoutingTest(unittest.TestCase):
    def run_case(self, reply=simulate):
        calls = []
        def handler(req):
            calls.append((req.headers.get("X-Fallback-Models"), json.loads(req.content)))
            return reply(req)
        with OpenAI(api_key="fixture", base_url=BASE, max_retries=0,
                    http_client=httpx2.Client(transport=httpx2.MockTransport(handler))) as c:
            result = compare(c)
        return calls, result

    def test_only_header_changes(self):
        calls, out = self.run_case()
        self.assertEqual([x[0] for x in calls], [None, BACKUP])
        self.assertEqual(calls[0][1], calls[1][1])
        self.assertFalse(calls[1][1]["stream"])
        self.assertEqual(out["outcome"], "fallback_observed")

    def test_no_retry_for_unrelated_errors(self):
        for status in (401, 402, 429, 503):
            with self.subTest(status=status):
                calls, out = self.run_case(lambda _: httpx2.Response(
                    status, json={"error": {"message": "upstream", "code": "other"}}))
                self.assertEqual(len(calls), 1)
                self.assertEqual(out["outcome"], "inconclusive")

    def test_primary_is_healthy(self):
        def success(req):
            req.headers["X-Fallback-Models"] = PRIMARY
            return simulate(req)
        calls, out = self.run_case(success)
        self.assertEqual(len(calls), 1)
        self.assertNotIn("B", out)

    def test_empty_text_does_not_pass(self):
        def empty(req):
            r = simulate(req)
            if r.status_code == 503:
                return r
            payload = r.json()
            payload["choices"][0]["message"]["content"] = ""
            return httpx2.Response(200, headers={"x-routara-routed-model": BACKUP,
                     "x-routara-requested-model": PRIMARY}, json=payload)
        self.assertEqual(self.run_case(empty)[1]["outcome"], "inconclusive")

    def test_inconsistent_or_missing_route(self):
        for route in (PRIMARY, None):
            def missing(req):
                r = simulate(req)
                if r.status_code == 200:
                    if route:
                        r.headers["x-routara-routed-model"] = route
                    else:
                        del r.headers["x-routara-routed-model"]
                return r
            self.assertEqual(self.run_case(missing)[1]["outcome"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
