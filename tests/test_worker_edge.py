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

    def test_only_valid_m3u_is_cached_and_served(self):
        self.assertIn('body.trim().startsWith("#EXTM3U")', self.worker)
        self.assertIn("await cache.put(cacheKey, fresh.clone())", self.worker)

    def test_upstream_failure_uses_last_known_good_cache(self):
        self.assertIn("if (cached)", self.worker)
        self.assertIn('headers.set("X-VELA-Stale", "1")', self.worker)
        self.assertIn('headers.set("X-VELA-Source", "edge-stale-fallback")', self.worker)

    def test_missing_cache_returns_explicit_gateway_error(self):
        self.assertIn("status: 502", self.worker)
        self.assertIn("no cached valid version exists", self.worker)

    def test_unknown_paths_fall_through_to_static_assets(self):
        self.assertIn("return env.ASSETS.fetch(request)", self.worker)

    def test_upstream_requests_have_bounded_timeout(self):
        self.assertIn("AbortSignal.timeout(8000)", self.worker)

if __name__ == "__main__":
    unittest.main()
