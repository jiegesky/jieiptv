import unittest
from pathlib import Path

class PlaylistWorkerContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = (Path(__file__).resolve().parents[1] / "worker.js").read_text(encoding="utf-8")

    def test_live_and_sports_routes_have_legacy_aliases(self):
        for route in ("/live.m3u", "/JIEGEX-IPTV.m3u"):
            self.assertIn(f'"{route}": "JIEGEX-IPTV.m3u"', self.worker)
        for route in ("/sports.m3u", "/VELA-SPORTS.m3u"):
            self.assertIn(f'"{route}": "VELA-SPORTS.m3u"', self.worker)

    def test_cors_and_read_only_methods_are_explicit(self):
        self.assertIn('"Access-Control-Allow-Origin": "*"', self.worker)
        self.assertIn('"Access-Control-Allow-Methods": "GET, HEAD, OPTIONS"', self.worker)
        self.assertIn('request.method === "OPTIONS"', self.worker)
        self.assertIn('["GET", "HEAD"].includes(request.method)', self.worker)

    def test_github_raw_is_primary_and_jsdelivr_is_mirror(self):
        self.assertIn("https://raw.githubusercontent.com/jiegex/jieiptv/main/", self.worker)
        self.assertIn("https://cdn.jsdelivr.net/gh/jiegex/jieiptv@main/", self.worker)

    def test_only_complete_m3u_is_cached_and_served(self):
        self.assertIn("function isValidM3u(body)", self.worker)
        self.assertIn('text.startsWith("#EXTM3U")', self.worker)
        self.assertIn("/^#EXTINF:/m.test(text)", self.worker)
        self.assertIn("await cache?.put(cacheKey, fresh.clone())", self.worker)

    def test_upstream_failure_uses_last_known_good_cache_with_cors(self):
        self.assertIn("if (cached)", self.worker)
        self.assertIn("Object.entries(CORS)", self.worker)
        self.assertIn('headers.set("X-VELA-Stale", "1")', self.worker)
        self.assertIn('headers.set("X-VELA-Source", "edge-stale-fallback")', self.worker)

    def test_missing_cache_returns_explicit_gateway_error(self):
        self.assertIn("status: 502", self.worker)
        self.assertIn("no cached valid version exists", self.worker)

    def test_unknown_paths_return_cors_aware_404_without_static_assets(self):
        self.assertIn('return new Response("Not Found", { status: 404, headers: CORS })', self.worker)
        self.assertNotIn("env.ASSETS.fetch(request)", self.worker)

    def test_cache_read_and_write_failures_are_best_effort(self):
        self.assertIn("cached = await cache.match(cacheKey)", self.worker)
        self.assertIn("await cache?.put(cacheKey, fresh.clone())", self.worker)
        self.assertIn("Edge cache is best-effort", self.worker)
        self.assertIn("cache write failure must not turn a valid upstream response into an error", self.worker)

    def test_upstream_requests_have_bounded_timeout(self):
        self.assertIn("AbortSignal.timeout(8000)", self.worker)

if __name__ == "__main__":
    unittest.main()
