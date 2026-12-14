import urllib.request
import concurrent.futures
import time
import re
from datetime import datetime, timezone, timedelta

# ==================== 1. 自定义专属足球源合并区 ====================
CUSTOM_FOOTBALL_M3U_URLS = [
    # 如有专属足球 .m3u 订阅链接，去掉下方 # 号并填入即可：
    # "https://example.com",
]
CUSTOM_FOOTBALL_STREAMS = [
    # 如有单条足球直播流，按 ("频道名", "播放地址") 格式填入：
    # ("专属英超直播", "http://xxx.xxx"),
]

# ==================== 2. 核心数据源与过滤配置 ====================
RAW_HOST = "https://raw.githubusercontent.com"
PRIMARY_SOURCE_URL = RAW_HOST + "/Guovin/iptv-api/gd/output/ipv4/result.m3u"

EXTRA_SOURCES = [
    RAW_HOST + "/fanmingming/live/main/tv/m3u/ipv6.m3u",
    RAW_HOST + "/YueChan/Live/main/APTV.m3u",
    RAW_HOST + "/ssili126/tv/main/itvlist.m3u",
    RAW_HOST + "/YanG-1989/m3u/main/Gather.m3u",
    RAW_HOST + "/suxuang/myIPTV/main/ipv4.m3u",
    "https://iptv-org." + "github.io/iptv/categories/sports.m3u",
    RAW_HOST + "/iptv-org/iptv/master/streams/hk.m3u",
    RAW_HOST + "/iptv-org/iptv/master/streams/tw.m3u",
    RAW_HOST + "/iptv-org/iptv/master/streams/mo.m3u"
]

OUTPUT_FILE = "live.m3u"
TIMEOUT = 7
MAX_SOURCES_NORMAL = 3
MAX_SOURCES_SPORTS = 6

# 热门省级卫视精选（按热度排序）
KEEP_SATELLITES = [
    "湖南卫视", "浙江卫视", "江苏卫视", "东方卫视",
    "北京卫视", "广东卫视", "深圳卫视", "山东卫视",
    "安徽卫视", "湖北卫视", "四川卫视", "天津卫视"
]

# 足球专属关键词（归入独立的 ⚽足球频道）
FOOTBALL_KW = [
    "足球", "英超", "西甲", "意甲", "德甲", "法甲", "欧冠", "亚冠", "中超", "世界杯", "欧洲杯",
    "五星体育", "广东体育", "劲爆体育", "爱尔达", "VS", "vs",
    "Soccer", "Football", "Premier League", "LaLiga", "Serie A", "Bundesliga", "Champions", "FIFA",
    "NOW Sports", "beIN", "Sky Sports", "TNT Sports", "DAZN", "ELEVEN", "SuperSport", "Setanta", "Sport TV"
]

# 篮球及综合体育关键词（归入 🏀体育频道）
SPORTS_KW = [
    "CCTV-5", "CCTV5", "体育", "篮球", "NBA", "CBA", "北京体育", "天津体育", "纬来体育", "博斯", "ESPN", "FOX Sports", "咪咕"
]

# 港澳台精品台与资讯台白名单（已剔除三立、年代、民视）
KEEP_HKTW = [
    "凤凰中文", "凤凰资讯", "凤凰香港", "凤凰卫视",
    "翡翠", "明珠", "无线新闻", "J2", "ViuTV", "HOY", "有线新闻",
    "TVBS", "中天", "东森", "台视", "中视", "华视", "公视",
    "寰宇", "非凡", "壹电视", "星空", "卫视中文", "天映", "美亚", "龙祥", "靖天", "澳亚", "澳视"
]

# 严格排除名单
EXCLUDE_KW = [
    "三立", "年代", "民视", "民視",
    "高尔夫", "网球", "围棋", "台球", "钓鱼", "搏击", "武术", "电竞", "游戏", "棋牌", "赛马", "赛车", "板球", "橄榄球", "棒球", "冰球",
    "Golf", "Tennis", "Cricket", "Racing", "Moto", "WWE", "UFC", "Poker", "Chess", "Fishing", "Horse", "Rugby", "Baseball", "Hockey",
    "购物", "購物", "慈济", "慈濟", "大爱", "大愛", "佛", "好消息", "生命", "广播", "廣播", "电台", "電台", "天气", "天氣", "交通"
]

# ==================== 3. 频道清洗与归一化引擎 ====================
TRAD_MAP = str.maketrans(
    "鳳凰資訊衛視無綫新聞東森財經綜合電影體育電視澳門台灣臺亞視華經劇樂線龍",
    "凤凰资讯卫视无线新闻东森财经综合电影体育电视澳门台湾台亚视华经剧乐线龙"
)

def clean_name(raw_name):
    name = raw_name.strip()
    if "vs" in name.lower():
        return re.sub(r'\[.*?\]', '', name).strip()
    name = name.translate(TRAD_MAP)
    name = re.sub(r'CCTV-?5\+', 'CCTV-5+', name, flags=re.IGNORECASE)
    name = re.sub(r'CCTV-?5(?!\+)', 'CCTV-5', name, flags=re.IGNORECASE)
    name = re.sub(r'\[.*?\]|\(.*?\)|高清|HD|FHD|4K|超清|标清|备用|粤语|国语|台|\d+M|\d+P', '', name, flags=re.IGNORECASE).strip()
    # 常见别名统一归并，避免重复频道
    alias = {"无线翡翠": "翡翠台", "TVB翡翠": "翡翠台", "无线明珠": "明珠台", "TVB明珠": "明珠台", "无线新闻": "无线新闻台"}
    return alias.get(name, name)

def classify(extinf, is_primary=True, is_sports_feed=False, force_football=False):
    g_match = re.search(r'group-title="([^"]+)"', extinf)
    group = g_match.group(1) if g_match else ""
    raw_name = extinf.split(",")[-1].strip()
    name = clean_name(raw_name)

    if not name or "更新时间" in raw_name or any(ex.lower() in name.lower() for ex in EXCLUDE_KW):
        return None

    l_match = re.search(r'tvg-logo="([^"]+)"', extinf)
    logo = l_match.group(1) if l_match else f"https://fanmingming.cn{name}.png"
    tag = lambda g: f'#EXTINF:-1 tvg-name="{name}" tvg-logo="{logo}" group-title="{g}",{name}'

    if force_football or any(k.lower() in name.lower() for k in FOOTBALL_KW):
        return tag("⚽足球频道")
    if is_sports_feed or ("体育" in group) or any(k.lower() in name.lower() for k in SPORTS_KW):
        return tag("📺央视频道") if name in ["CCTV-5", "CCTV-5+"] else tag("🏀体育频道")
    if any(k.lower() in name.lower() for k in KEEP_HKTW):
        return tag("🌊港·澳·台")
    if is_primary and "央视频道" in group:
        return tag("📺央视频道")
    for sat in KEEP_SATELLITES:
        if sat == name or (sat in name and len(name) <= 6):
            return f'#EXTINF:-1 tvg-name="{sat}" tvg-logo="https://fanmingming.cn{sat}.png" group-title="📡卫视频道",{sat}'
    return None

# ==================== 4. 真实流媒体测速验证 ====================
def fetch_text(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"拉取跳过 ({url}): {e}")
        return ""

def verify_stream(item):
    extinf, url = item
    start = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "okhttp/4.10.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status in (200, 206):
                head = resp.read(512).decode("utf-8", errors="ignore")
                # 验证必须是有效的 M3U8 列表或二进制视频流分片，拦截 HTML 报错页面
                if "<html" in head.lower() or "<!doctype" in head.lower():
                    return None
                if "#EXTM3U" in head or ".ts" in head or len(head) >= 128:
                    return (round(time.time() - start, 3), extinf, url)
    except Exception:
        pass
    return None

# ==================== 5. 主流程调度与输出 ====================
def parse_m3u(text, seen, candidates, **kwargs):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for i in range(len(lines) - 1):
        if lines[i].startswith("#EXTINF:") and lines[i+1].startswith("http"):
            url = lines[i+1]
            if url not in seen:
                res = classify(lines[i], **kwargs)
                if res:
                    candidates.append((res, url))
                    seen.add(url)

def main():
    candidates, seen = [], set()

    for name, url in CUSTOM_FOOTBALL_STREAMS:
        if url not in seen:
            candidates.append((f'#EXTINF:-1 tvg-name="{name}" group-title="⚽足球频道",{name}', url))
            seen.add(url)
    for fb_url in CUSTOM_FOOTBALL_M3U_URLS:
        parse_m3u(fetch_text(fb_url), seen, candidates, is_primary=False, force_football=True)

    parse_m3u(fetch_text(PRIMARY_SOURCE_URL), seen, candidates, is_primary=True)
    for extra_url in EXTRA_SOURCES:
        parse_m3u(fetch_text(extra_url), seen, candidates, is_primary=False, is_sports_feed=("sports.m3u" in extra_url))

    print(f"共收集 {len(candidates)} 条候选源，开始并发测速...")
    valid = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=45) as ex:
        for r in ex.map(verify_stream, candidates):
            if r:
                valid.append(r)

    grouped = {}
    for lat, extinf, url in valid:
        g = re.search(r'group-title="([^"]+)"', extinf).group(1)
        n = extinf.split(",")[-1].strip()
        grouped.setdefault((g, n), []).append((lat, extinf, url))

    g_prio = {"📺央视频道": 1, "📡卫视频道": 2, "⚽足球频道": 3, "🏀体育频道": 4, "🌊港·澳·台": 5}
    fb_prio = ["VS", "vs", "风云足球", "广东体育", "五星体育", "劲爆体育", "爱尔达", "beIN", "Sky Sports", "DAZN"]
    hk_prio = ["凤凰中文", "凤凰资讯", "凤凰香港", "翡翠", "明珠", "无线新闻", "TVBS", "中天", "东森", "星空", "天映"]

    def sort_key(k):
        g, n = k
        gr = g_prio.get(g, 99)
        if g == "📡卫视频道":
            nr = KEEP_SATELLITES.index(n) if n in KEEP_SATELLITES else 999
        elif g == "📺央视频道":
            m = re.search(r'CCTV-(\d+)', n)
            nr = int(m.group(1)) if m else 99
        elif g == "⚽足球频道":
            nr = next((i for i, kw in enumerate(fb_prio) if kw in n), 99)
        elif g == "🌊港·澳·台":
            nr = next((i for i, kw in enumerate(hk_prio) if kw in n), 99)
        else:
            nr = 0
        return (gr, nr, n)

    sorted_keys = sorted(grouped.keys(), key=sort_key)
    now_bj = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    epg = "https://gh-proxy.com" + RAW_HOST + "/Guovin/iptv-api/refs/heads/master/output/epg/epg.gz"

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(f'#EXTM3U x-tvg-url="{epg}"\n')
        if sorted_keys:
            first_url = sorted(grouped[sorted_keys[0]], key=lambda x: x[0])[0][2]
            f.write(f'#EXTINF:-1 group-title="🕘更新时间",北京时间 {now_bj}\n{first_url}\n')
        kept = 0
        for k in sorted_keys:
            limit = MAX_SOURCES_SPORTS if k[0] in ["⚽足球频道", "🏀体育频道"] else MAX_SOURCES_NORMAL
            for lat, extinf, url in sorted(grouped[k], key=lambda x: x[0])[:limit]:
                f.write(f"{extinf}\n{url}\n")
                kept += 1

    print(f"优化完成！有效连通 {len(valid)} 条，最终优选保留 {kept} 条秒播源。")

if __name__ == "__main__":
    main()
