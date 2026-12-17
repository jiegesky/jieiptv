import concurrent.futures
import html
import os
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

# JIEGEX-IPTV: IPv4-first playlist builder. The checker measures stream response
# latency; actual playback smoothness still depends on the broadcaster/CDN and
# the viewer's network, so only verified public streams are retained.

RAW = "https://raw.githubusercontent.com"
LOGO = "https://velatv.jiegex.workers.dev/logos/"
LOGO_EXT = ".svg"
PRIMARY = [
    RAW + "/Guovin/iptv-api/gd/output/ipv4/result.m3u",
    RAW + "/Guovin/iptv-api/master/output/ipv4/result.m3u",
    RAW + "/Guovin/iptv-api/gd/output/result.m3u",
]
EXTRA = [
    RAW + "/fanmingming/live/main/tv/m3u/ipv6.m3u",
    RAW + "/fanmingming/live/main/tv/m3u/global.m3u",
    RAW + "/YueChan/Live/main/APTV.m3u",
    RAW + "/ssili126/tv/main/itvlist.m3u",
    RAW + "/YanG-1989/m3u/main/Gather.m3u",
    RAW + "/suxuang/myIPTV/main/ipv4.m3u",
    "https://iptv-org.github.io/iptv/categories/sports.m3u",
    RAW + "/iptv-org/iptv/master/streams/hk.m3u",
    RAW + "/iptv-org/iptv/master/streams/tw.m3u",
    RAW + "/iptv-org/iptv/master/streams/mo.m3u",
    RAW + "/iptv-org/iptv/master/streams/cn.m3u",
]
CUSTOM_FOOTBALL_M3U_URLS = []
CUSTOM_FOOTBALL_STREAMS = []

OUTPUT = "JIEGEX-IPTV.m3u"
SOURCE_TIMEOUT = 12
STREAM_TIMEOUT = 8
MIN_VALID_CHANNELS = 30
SOURCE_WORKERS = 12
CHECK_WORKERS = 24
MAX_BACKUPS = 2

KEEP_SATELLITES = [
    "北京卫视", "湖南卫视", "浙江卫视", "江苏卫视", "河南卫视",
    "东方卫视", "广东卫视", "深圳卫视", "山东卫视", "安徽卫视",
    "湖北卫视", "四川卫视", "天津卫视", "河北卫视", "山西卫视",
    "内蒙古卫视", "辽宁卫视", "吉林卫视", "黑龙江卫视", "东南卫视",
    "江西卫视", "广西卫视", "海南卫视", "重庆卫视", "贵州卫视",
    "云南卫视", "西藏卫视", "陕西卫视", "甘肃卫视", "青海卫视",
    "宁夏卫视", "新疆卫视", "兵团卫视"
]
NEWS_KW = ["无线新闻", "TVBS新闻", "TVBS News", "凤凰资讯", "东森新闻", "中天新闻", "寰宇新闻", "有线新闻", "Bloomberg", "Al Jazeera", "DW News", "NHK World", "CNA"]
FOOTBALL_KW = [
    "足球", "英超", "西甲", "意甲", "德甲", "法甲", "欧冠", "亚冠",
    "中超", "世界杯", "欧洲杯",
    "爱尔达", "Soccer", "Football", "Premier League", "LaLiga",
    "Serie A", "Bundesliga", "Champions", "FIFA", 
    "beIN", "Sky Sports", "TNT Sports", "DAZN"
]
BASKETBALL_KW = ["篮球", "NBA", "CBA"]
SPORTS_KW = [
    "CCTV-5", "CCTV5", "体育", "广东体育", "五星体育", "北京体育", "天津体育",
    "纬来体育", "博斯", "ESPN", "FOX Sports", "咪咕"
]
KEEP_HKTW = [
    "凤凰卫视", "凤凰中文", "凤凰资讯", "香港卫视", "香港31台", "香港32台", "澳门卫视", "澳门莲花",
    "澳亚", "澳视", "翡翠", "明珠", "星河", "无线", "TVB", "J2", "星空",
    "卫视中文", "卫视电影", "卫视西片", "TVBS", "中天", "东森", "中视",
    "华视", "非凡", "寰宇", "壹电视", "Now", "ViuTV", "HOY", "有线",
    "千禧", "美亚", "天映", "华娱", "东风", "Cinemax", "AXN",
    "Channel V", "V音乐", "音乐台", "MTV", "纬来电影", "纬来戏剧", "纬来综合", "东森综合", "八大",
    "龙祥", "阳光卫视", "国家地理", "Discovery", "探索", "动物星球"
]
EXCLUDE_KW = [
    "凤凰香港", "凤凰电影", "凤凰美洲", "凤凰欧洲", "日本", "NHK", "富士",
    "朝日", "TBS", "东京", "日剧", "翡翠北美", "华丽翡翠", "翡翠1", "翡翠2",
    "三立", "年代", "民视", "民視", "高尔夫", "网球", "围棋", "台球", "钓鱼",
    "搏击", "武术", "电竞", "游戏", "棋牌", "赛马", "赛车", "板球", "橄榄球",
    "棒球", "冰球", "Golf", "Tennis", "Cricket", "Racing", "Moto", "WWE",
    "UFC", "购物", "購物", "慈济", "慈濟", "大爱", "大愛", "佛", "好消息",
    "生命", "广播", "廣播", "电台", "電台", "天气", "交通"
]
PROVINCES = [
    "河南", "北京", "天津", "上海", "重庆", "河北", "山西", "内蒙古",
    "辽宁", "吉林", "黑龙江", "江苏", "浙江", "安徽", "福建", "江西",
    "山东", "湖北", "湖南", "广东", "广西", "海南", "四川", "贵州",
    "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆"
]
TRAD_MAP = str.maketrans(
    "鳳凰資訊衛視無綫新聞東森財經綜合電影體育電視澳門台灣臺亞視華經劇樂線龍風華娛樂千禧陽光探索動物蓮",
    "凤凰资讯卫视无线新闻东森财经综合电影体育电视澳门台湾台亚视华经剧乐线龙风华娱乐千禧阳光探索动物莲"
)
HEADERS = {"User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

def logo_filename(name):
    return "ch-" + "-".join(format(ord(char), "x") for char in name) + ".svg"

def ensure_logo(name):
    os.makedirs("logos", exist_ok=True)
    path = os.path.join("logos", logo_filename(name))
    if os.path.exists(path):
        return
    label = html.escape(name[:16])
    size = 35 if len(name) > 9 else 48
    artwork = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 270">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop stop-color="#123b5c"/><stop offset="1" stop-color="#061426"/>'
        '</linearGradient><radialGradient id="r"><stop stop-color="#2b86b8" stop-opacity=".32"/>'
        '<stop offset="1" stop-color="#2b86b8" stop-opacity="0"/></radialGradient></defs>'
        '<rect width="480" height="270" rx="24" fill="url(#g)"/>'
        '<circle cx="240" cy="118" r="160" fill="url(#r)"/>'
        '<path d="M35 222H445" stroke="#d7a638" stroke-opacity=".75" stroke-width="3"/>'
        f'<text x="240" y="143" fill="#f4f8fc" font-family="Arial,sans-serif" font-size="{size}" '
        f'font-weight="700" text-anchor="middle">{label}</text>'
        '<text x="240" y="190" fill="#80b4d4" font-family="Arial,sans-serif" font-size="15" '
        'letter-spacing="5" text-anchor="middle">JIEGEX · VELA TV</text></svg>'
    )
    with open(path, "w", encoding="utf-8") as file:
        file.write(artwork)

def clean_name(raw):
    name = raw.strip().translate(TRAD_MAP)
    name = re.sub(r"CCTV-?5\+", "CCTV-5+", name, flags=re.I)
    name = re.sub(r"CCTV-?5(?!\+)", "CCTV-5", name, flags=re.I)
    name = re.sub(r"\[.*?\]|\(.*?\)|高清|HD|FHD|4K|超清|标清|备用|粤语|国语|\d+M|\d+P", "", name, flags=re.I).strip()
    aliases = {
        "上海东方卫视": "东方卫视", "上海卫视": "东方卫视",
        "福建东南卫视": "东南卫视", "福建卫视": "东南卫视",
        "凤凰卫视中文": "凤凰中文", "凤凰中文台": "凤凰中文",
        "凤凰卫视资讯": "凤凰资讯", "凤凰资讯台": "凤凰资讯",
        "无线新闻": "无线新闻台", "TVB新闻": "无线新闻台",
        "华娱": "华娱卫视", "东风": "东风卫视", "RTHK31": "香港31台", "RTHK 31": "香港31台", "RTHK32": "香港32台", "RTHK 32": "香港32台", "港台31": "香港31台", "港台32": "香港32台", "RTHK31": "香港31台", "RTHK 31": "香港31台", "RTHK32": "香港32台", "RTHK 32": "香港32台", "港台31": "香港31台", "港台32": "香港32台"
    }
    if name in aliases:
        return aliases[name]
    if "星河" in name:
        return "TVB星河台"
    if "翡翠" in name and not any(x in name for x in ("北美", "华丽")):
        return "翡翠台"
    if "明珠" in name:
        return "明珠台"
    if "channel v" in name.lower() or "v音乐" in name.lower():
        return "Channel [V] 音乐台"
    return name

def local_station_rank(name):
    # Prefer a province's general/main channel over niche local channels.
    for token in ("综合频道", "综合", "新闻综合", "新闻", "一套", "公共"):
        if token in name:
            return ("综合频道", "综合", "新闻综合", "新闻", "一套", "公共").index(token)
    return 99

def add_cctv5_central_entries(output_groups):
    """Expose the sports feeds in Central TV without removing their Sports entries."""
    for channel_name in ("CCTV-5", "CCTV-5+"):
        sports_entries = output_groups.get(("🏅 体育频道", channel_name), [])
        if sports_entries:
            central_entries = [
                (latency, re.sub(
                    r'group-title="[^"]+"',
                    'group-title="📺 央视频道"',
                    ext,
                    count=1,
                ), url)
                for latency, ext, url in sports_entries
            ]
            output_groups.setdefault(("📺 央视频道", channel_name), central_entries)


def classify(extinf, is_primary=False, is_sports=False, force_fb=False):
    raw_name = extinf.split(",")[-1].strip()
    name = clean_name(raw_name)
    if not name or "更新时间" in raw_name:
        return None
    if any(k.lower() in (raw_name + " " + name).lower() for k in EXCLUDE_KW):
        return None
    if re.fullmatch(r"CGTN(?:阿语|法语|西语|英语)", name):
        return None
    gm = re.search(r'group-title="([^"]+)"', extinf)
    source_group = gm.group(1) if gm else ""
    logo = f"{LOGO}{logo_filename(name)}"
    def tag(group):
        return f'#EXTINF:-1 tvg-name="{name}" tvg-logo="{logo}" group-title="{group}",{name}'

    if re.fullmatch(r"CCTV[- ]?5\\+?", name, re.I) or any(
        token.lower() in name.lower() for token in ("广东体育", "五星体育", "纬来体育", "东森体育", "ELTA体育", "Now Sports", "劲爆体育")
    ):
        return tag("🏅 体育频道")
    if re.search(r"足球频道|篮球频道|足球赛事|篮球赛事|赛事直播", source_group):
        return tag("⚽ 赛事直播")
    if force_fb or any(k.lower() in name.lower() for k in FOOTBALL_KW):
        return tag("⚽ 赛事直播")
    if any(k.lower() in name.lower() for k in BASKETBALL_KW):
        return tag("⚽ 赛事直播")
    if re.fullmatch(r"CCTV[- ]?5\\+?", name, re.I):
        return tag("🏅 体育频道")
    if is_sports or "体育" in source_group or any(k.lower() in name.lower() for k in SPORTS_KW) or any(
        token.lower() in name.lower() for token in ("now sports", "elta", "东森体育", "纬来体育", "五星体育", "广东体育")
    ):
        return tag("🏅 体育频道")
    if any(k.lower() in name.lower() for k in KEEP_HKTW):
        return tag("🌏 港澳频道")
    if any(k.lower() in name.lower() for k in NEWS_KW):
        return tag("🌏 港澳频道")
    if re.fullmatch(r"CCTV[- ]?(?:[1-4]|[6-9]|1[0-7])\\+?", name, re.I):
        return tag("📺 央视频道")
    if "央视频道" in source_group or re.match(r"CCTV[- ]?\\d", name, re.I):
        return tag("📺 央视频道")
    if name in KEEP_SATELLITES:
        return tag("📡 卫视频道")
    if "河南" in name and any(x in name for x in ("都市", "梨园", "梨園")):
        return tag("📡 卫视频道")
    return None

def fetch_text(url, retries=2):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=SOURCE_TIMEOUT) as response:
                body = response.read().decode("utf-8-sig", errors="ignore")
            if "#EXTM3U" in body or "#EXTINF" in body:
                return url, body
        except Exception:
            if attempt + 1 < retries:
                time.sleep(0.4 * (attempt + 1))
    return url, ""

def fetch_sources(urls):
    results = {}
    unique = list(dict.fromkeys(urls))
    with concurrent.futures.ThreadPoolExecutor(max_workers=SOURCE_WORKERS) as pool:
        for url, body in pool.map(fetch_text, unique):
            results[url] = body
    return results

def parse_m3u(body, seen, candidates, **kwargs):
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    for i in range(len(lines) - 1):
        if lines[i].startswith("#EXTINF:") and lines[i + 1].startswith(("http://", "https://")):
            url = lines[i + 1]
            if url in seen:
                continue
            formatted = classify(lines[i], **kwargs)
            if formatted:
                station = clean_name(lines[i].split(",")[-1].strip())
                ensure_logo(station)
                candidates.append((formatted, url))
                seen.add(url)

def parse_hls_target(body, base_url):
    """Return the lightest master variant or latest media segment."""
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if not lines or lines[0].lstrip("\ufeff") != "#EXTM3U":
        return None
    variants = []
    for index, line in enumerate(lines[:-1]):
        if line.startswith("#EXT-X-STREAM-INF:"):
            next_uri = next((item for item in lines[index + 1:] if not item.startswith("#")), None)
            if next_uri:
                bandwidth = re.search(r"(?:AVERAGE-BANDWIDTH|BANDWIDTH)=(\d+)", line)
                variants.append((int(bandwidth.group(1)) if bandwidth else 10**12,
                                 urllib.parse.urljoin(base_url, next_uri)))
    if variants:
        return "playlist", min(variants, key=lambda item: item[0])[1]
    segments = [line for line in lines if not line.startswith("#")]
    if segments:
        return "segment", urllib.parse.urljoin(base_url, segments[-1])
    return None


def is_media_payload(data, url, content_type=""):
    """Reject HTML/error pages and obviously invalid MPEG-TS responses."""
    sample = data[:512].lstrip().lower()
    if not data or sample.startswith((b"<html", b"<!doctype", b"<?xml", b'{"error', b"[{")):
        return False
    if any(token in sample for token in (b"access denied", b"404 not found", b"502 bad gateway",
                                          b"503 service unavailable", b"forbidden")):
        return False
    path = urllib.parse.urlparse(url).path.lower()
    if path.endswith(".ts") or "video/mp2t" in (content_type or "").lower():
        if len(data) < 564:
            return False
        return any(data[offset] == data[offset + 188] == data[offset + 376] == 0x47
                   for offset in range(min(188, len(data) - 376)))
    if path.endswith((".m4s", ".mp4")):
        return any(box in data[:512] for box in (b"moof", b"styp", b"ftyp"))
    return len(data) >= 512


def read_first_hls_segment(url, depth=0):
    if depth > 2:
        return False
    req = urllib.request.Request(url, headers={**HEADERS, "Range": "bytes=0-65535"})
    with urllib.request.urlopen(req, timeout=STREAM_TIMEOUT) as response:
        data = response.read(65536)
        content_type = response.headers.get("Content-Type", "")
        if response.status not in (200, 206) or not data:
            return False
        if data.lstrip().startswith(b"#EXTM3U") or data.startswith(b"\xef\xbb\xbf#EXTM3U"):
            body = data.decode("utf-8", errors="ignore")
            target = parse_hls_target(body, response.geturl())
            if not target:
                return False
            kind, target_url = target
            if kind == "playlist":
                return read_first_hls_segment(target_url, depth + 1)
            segment_req = urllib.request.Request(
                target_url, headers={**HEADERS, "Range": "bytes=0-4095"}
            )
            with urllib.request.urlopen(segment_req, timeout=STREAM_TIMEOUT) as segment_response:
                chunk = segment_response.read(4096)
                return (segment_response.status in (200, 206) and
                        is_media_payload(chunk, segment_response.geturl(),
                                         segment_response.headers.get("Content-Type", "")))
        return is_media_payload(data, response.geturl(), content_type)

def verify_stream(item):
    extinf, url = item
    started = time.monotonic()
    try:
        if read_first_hls_segment(url):
            return (time.monotonic() - started, extinf, url)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        pass
    except Exception:
        pass
    return None

def main():
    candidates, seen = [], set()
    custom = [u for u in CUSTOM_FOOTBALL_M3U_URLS]
    urls = PRIMARY + EXTRA + custom
    source_data = fetch_sources(urls)

    # IPv4 primary source has priority; fall back only when unavailable.
    primary_body = next((source_data.get(url, "") for url in PRIMARY if source_data.get(url)), "")
    if primary_body:
        parse_m3u(primary_body, seen, candidates, is_primary=True)
    for url in EXTRA:
        body = source_data.get(url, "")
        if body:
            parse_m3u(body, seen, candidates, is_sports=("sports.m3u" in url))
    for url in custom:
        if source_data.get(url):
            parse_m3u(source_data[url], seen, candidates, force_fb=True)
    for name, url in CUSTOM_FOOTBALL_STREAMS:
        if url not in seen:
            ensure_logo(name)
            candidates.append((f'#EXTINF:-1 tvg-name="{name}" tvg-logo="{LOGO}{logo_filename(name)}" group-title="⚽ 赛事直播",{name}', url))
            seen.add(url)

    print(f"已从 {len(urls)} 个地址并发读取源，收集 {len(candidates)} 条候选，开始测速。")
    with concurrent.futures.ThreadPoolExecutor(max_workers=CHECK_WORKERS) as pool:
        checked = list(pool.map(verify_stream, candidates))
    valid = [x for x in checked if x]
    print(f"测速通过 {len(valid)} 条。")

    grouped = {}
    for latency, ext, url in valid:
        group_match = re.search(r'group-title="([^"]+)"', ext)
        group = group_match.group(1) if group_match else "其他"
        name = ext.split(",")[-1].strip()
        grouped.setdefault((group, name), []).append((latency, ext, url))

    if len(grouped) < MIN_VALID_CHANNELS and os.path.exists(OUTPUT):
        print(f"有效频道仅 {len(grouped)} 个（阈值 {MIN_VALID_CHANNELS}），熔断保护：不覆盖旧播放列表。")
        return

    # One main local channel per province; Henan is deliberately listed first.
    local = {}
    for (group, name), entries in grouped.items():
        if group != "🏙️地方频道":
            continue
        province = next((p for p in PROVINCES if p in name), None)
        if province:
            candidate = (local_station_rank(name), min(x[0] for x in entries), name, entries)
            if province not in local or candidate[:2] < local[province][:2]:
                local[province] = candidate

    output_groups = {}
    for key, entries in grouped.items():
        if key[0] != "🏙️地方频道":
            output_groups[key] = entries
    for province, (_, _, name, entries) in local.items():
        output_groups[("🏙️地方频道", name)] = entries

    add_cctv5_central_entries(output_groups)

    group_order = {
        "📺 央视频道": 1, "📡 卫视频道": 2, "🌏 港澳频道": 3,
        "🏅 体育频道": 4, "⚽ 赛事直播": 5
    }
    satellite_order = {name: i for i, name in enumerate(KEEP_SATELLITES)}
    football_order = ["英超", "西甲", "意甲", "德甲", "法甲", "欧冠", "亚冠", "中超", "世界杯", "欧洲杯"]
    hk_order = ["凤凰卫视", "凤凰中文", "凤凰资讯", "翡翠台", "明珠台", "TVB Plus", "TVB星河台", "无线新闻台", "香港31台", "香港卫视", "HOY TV", "ViuTV", "TVBS新闻台", "TVBS亚洲", "澳门卫视", "澳视澳门", "澳视卫星", "东森超视"]
    sports_order = ["CCTV-5", "CCTV-5+", "广东体育", "五星体育", "北京体育", "天津体育", "劲爆体育", "咪咕体育", "纬来体育", "博斯体育", "ESPN"]
    def sort_key(key):
        group, name = key
        rank = group_order.get(group, 99)
        if group == "📡 卫视频道":
            sub = satellite_order.get(name, 999)
        elif group == "📺 央视频道":
            match = re.fullmatch(r"CCTV[- ]?(\d+)(\+?)", name, re.I)
            if match:
                number = int(match.group(1))
                is_core = 1 <= number <= 17 and (not match.group(2) or number == 5)
                sub = number * 10 + (5 if match.group(2) else 0) if is_core else 999
            else:
                sub = 999
        elif group == "🏅 体育频道":
            sub = next((i for i, word in enumerate(sports_order) if word in name), 999)
        elif group == "⚽ 赛事直播":
            sub = next((i for i, word in enumerate(football_order) if word in name), 99)
        elif group == "🌏 港澳频道":
            sub = next((i for i, word in enumerate(hk_order) if word in name), 99)
        else:
            sub = 0
        return rank, sub, name

    sorted_keys = sorted(output_groups, key=sort_key)
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    epg = RAW + "/Guovin/iptv-api/refs/heads/master/output/epg/epg.gz"
    lines = [f'#EXTM3U x-tvg-url="{epg}"', f"# JIEGEX-UPDATED: {now}"]
    kept = 0
    for key in sorted_keys:
        group, name = key
        limit = 1 if group == "🏙️地方频道" else MAX_BACKUPS
        for _, ext, url in sorted(output_groups[key], key=lambda x: x[0])[:limit]:
            lines.extend((ext, url))
            kept += 1

    playlist_text = "\n".join(lines) + "\n"
    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as file:
        file.write(playlist_text)
    # Keep the legacy subscription URL byte-for-byte aligned with the canonical five-group list.
    with open("live.m3u", "w", encoding="utf-8", newline="\n") as file:
        file.write(playlist_text)

    # Publish a static compatibility alias for the curated VELA sports playlist.
    # The source remains VELA-SPORTS.m3u; never rebuild or alter its channel content here.
    shutil.copyfile("VELA-SPORTS.m3u", "sports.m3u")
    print(f"完成：频道 {len(output_groups)} 个，播放地址 {kept} 条；同步输出 {OUTPUT}、live.m3u 与 sports.m3u。")

if __name__ == "__main__":
    main()
