import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

const source = await readFile(new URL("../worker.js", import.meta.url), "utf8");
const worker = (await import("data:text/javascript;base64," + Buffer.from(source).toString("base64"))).default;
const liveUrl = "https://velatv.jiegex.workers.dev/live.m3u";
const primaryUrl = "https://raw.githubusercontent.com/jiegex/jieiptv/main/JIEGEX-IPTV.m3u";
const mirrorUrl = "https://cdn.jsdelivr.net/gh/jiegex/jieiptv@main/JIEGEX-IPTV.m3u";
const validPlaylist = "#EXTM3U\n#EXTINF:-1,Test\nhttps://stream.example/live.m3u8\n";

function installGlobals(t, { fetchImpl, cache }) {
  const fetchDescriptor = Object.getOwnPropertyDescriptor(globalThis, "fetch");
  const cachesDescriptor = Object.getOwnPropertyDescriptor(globalThis, "caches");
  Object.defineProperty(globalThis, "fetch", { value: fetchImpl, configurable: true, writable: true });
  Object.defineProperty(globalThis, "caches", { value: { default: cache }, configurable: true, writable: true });
  t.after(() => {
    if (fetchDescriptor) Object.defineProperty(globalThis, "fetch", fetchDescriptor);
    else delete globalThis.fetch;
    if (cachesDescriptor) Object.defineProperty(globalThis, "caches", cachesDescriptor);
    else delete globalThis.caches;
  });
}

function mapCache(entries = new Map()) {
  return {
    entries,
    async match(request) { return entries.get(request.url)?.clone(); },
    async put(request, response) { entries.set(request.url, response.clone()); },
  };
}

test("legacy stale cache receives CORS headers when upstreams fail", async (t) => {
  const cache = mapCache(new Map([[liveUrl, new Response(validPlaylist, {
    status: 200,
    headers: { "Content-Type": "audio/x-mpegurl" },
  })]]));
  installGlobals(t, {
    cache,
    fetchImpl: async () => new Response("upstream unavailable", { status: 503 }),
  });
  const response = await worker.fetch(new Request(liveUrl));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  assert.equal(response.headers.get("x-vela-source"), "edge-stale-fallback");
  assert.equal(response.headers.get("x-vela-stale"), "1");
  assert.match(await response.text(), /^#EXTM3U/);
});

test("cache read failure does not block a healthy primary playlist", async (t) => {
  installGlobals(t, {
    cache: {
      async match() { throw new Error("cache read unavailable"); },
      async put() {},
    },
    fetchImpl: async (url) => {
      assert.equal(url, primaryUrl);
      return new Response(validPlaylist, { status: 200 });
    },
  });
  const response = await worker.fetch(new Request(liveUrl));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  assert.equal(response.headers.get("x-vela-source"), "github-primary");
});

test("cache write failure does not discard a healthy upstream playlist", async (t) => {
  installGlobals(t, {
    cache: {
      async match() { return null; },
      async put() { throw new Error("cache write unavailable"); },
    },
    fetchImpl: async (url) => {
      assert.equal(url, primaryUrl);
      return new Response(validPlaylist, { status: 200 });
    },
  });
  const response = await worker.fetch(new Request(liveUrl));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  assert.match(await response.text(), /^#EXTM3U/);
});

test("primary source failure falls through to the jsDelivr mirror", async (t) => {
  installGlobals(t, {
    cache: mapCache(),
    fetchImpl: async (url) => {
      if (url === primaryUrl) return new Response("primary unavailable", { status: 503 });
      assert.equal(url, mirrorUrl);
      return new Response(validPlaylist, { status: 200 });
    },
  });
  const response = await worker.fetch(new Request(liveUrl));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  assert.equal(response.headers.get("x-vela-source"), "github-mirror");
});

test("invalid HTTP 200 payloads are rejected and do not overwrite stale cache", async (t) => {
  const cache = mapCache(new Map([[liveUrl, new Response(validPlaylist, { status: 200 })]]));
  installGlobals(t, {
    cache,
    fetchImpl: async () => new Response("<html>not a playlist</html>", { status: 200 }),
  });
  const response = await worker.fetch(new Request(liveUrl));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("x-vela-source"), "edge-stale-fallback");
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  assert.match(await response.text(), /^#EXTM3U/);
});

test("unknown paths return a CORS-aware 404 without an asset binding", async () => {
  const response = await worker.fetch(new Request("https://velatv.jiegex.workers.dev/unknown"));
  assert.equal(response.status, 404);
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  assert.equal(await response.text(), "Not Found");
});
