const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Range",
  "Access-Control-Max-Age": "86400",
};
const SOURCES = {
  "/live.m3u": "JIEGEX-IPTV.m3u",
  "/JIEGEX-IPTV.m3u": "JIEGEX-IPTV.m3u",
  "/sports.m3u": "VELA-SPORTS.m3u",
  "/VELA-SPORTS.m3u": "VELA-SPORTS.m3u",
};
function isValidM3u(body) {
  const text = body.trimStart();
  return text.startsWith("#EXTM3U")
    && /^#EXTINF:/m.test(text)
    && /^(?:https?|rtmp|rtsp|udp):\/\//im.test(text);
}
function playlistHeaders(extra = {}) {
  return new Headers({
    ...CORS,
    "Content-Type": "audio/x-mpegurl; charset=utf-8",
    "Cache-Control": "public, max-age=300, s-maxage=86400, stale-if-error=604800",
    "X-Content-Type-Options": "nosniff",
    ...extra,
  });
}
export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    if (!["GET", "HEAD"].includes(request.method)) return new Response("Method Not Allowed", { status: 405, headers: CORS });
    const file = SOURCES[url.pathname];
    if (!file) return new Response("Not Found", { status: 404, headers: CORS });
    let cache = null;
    let cached = null;
    const cacheKey = new Request(new URL(url.pathname, url.origin).toString(), { method: "GET" });
    try {
      cache = caches.default;
      cached = await cache.match(cacheKey);
    } catch {
      // Edge cache is best-effort; an unavailable cache must not block upstream delivery.
    }
    const sources = [
      "https://raw.githubusercontent.com/jiegex/jieiptv/main/" + file,
      "https://cdn.jsdelivr.net/gh/jiegex/jieiptv@main/" + file,
    ];
    for (const source of sources) {
      try {
        const upstream = await fetch(source, {
          headers: { "User-Agent": "JIEGEX-VELA-Playlist-Edge/1.0", "Accept": "audio/x-mpegurl, application/vnd.apple.mpegurl, text/plain, */*" },
          signal: AbortSignal.timeout(8000),
        });
        if (!upstream.ok) continue;
        const body = await upstream.text();
        if (!isValidM3u(body)) continue;
        const headers = playlistHeaders({ "X-VELA-Source": source.includes("cdn.jsdelivr.net") ? "github-mirror" : "github-primary" });
        const fresh = new Response(body, { status: 200, headers });
        try {
          await cache?.put(cacheKey, fresh.clone());
        } catch {
          // A cache write failure must not turn a valid upstream response into an error.
        }
        return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : fresh;
      } catch {
        // Try the mirror before falling back to the last known-good cached playlist.
      }
    }
    if (cached) {
      const headers = new Headers(cached.headers);
      for (const [key, value] of Object.entries(CORS)) headers.set(key, value);
      headers.set("X-VELA-Source", "edge-stale-fallback");
      headers.set("X-VELA-Stale", "1");
      return request.method === "HEAD" ? new Response(null, { status: cached.status, headers }) : new Response(cached.body, { status: cached.status, headers });
    }
    return new Response("Playlist upstreams unavailable and no cached valid version exists", {
      status: 502, headers: { ...CORS, "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
    });
  },
};
