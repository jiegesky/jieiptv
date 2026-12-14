import urllib.request
import concurrent.futures
import time
import re
from datetime import datetime, timezone, timedelta

# 1. 主直播源与多路全网补充源（已新增全球体育专库与多路聚合源）
RAW_HOST = "https://raw.githubusercontent.com"
PRIMARY_SOURCE_URL = RAW_HOST + "/Guovin/iptv-api/gd/output/ipv4/result.m3u"

EXTRA_SOURCES = [
    RAW_HOST + "/fanmingming/live/main/tv/m3u/ipv6.m3u",
    RAW_HOST + "/YueChan/Live/main/APTV.m3u",
    RAW_HOST + "/ssili126/tv/main/itvlist.m3u",
    RAW_HOST + "/YanG-1989/m3u/main/Gather.m3u",
    "https://iptv-org.github.io/iptv/categories/sports.m3u",
    RAW_HOST + "/iptv-org/iptv/master/streams/hk.m3u",
    RAW_HOST + "/iptv-org/iptv/master/streams/tw.m3u",
    RAW_HOST + "/iptv-org/iptv/master/streams/mo.m3u"
]

OUTPUT_FILE = "live.m3u"
TIMEOUT = 7

# 2. 热门省级卫视精选（仅保留这 12 个热门大省卫视，按热度排序）
KEEP_SATELLITE_CHANNELS = [
    "湖南卫视", "浙江卫视", "江苏卫视", "东方卫视",
    "北京卫视", "广东卫视", "深圳卫视", "山东卫视",
    "安徽卫视", "湖北卫视", "四川卫视", "天津卫视"
]

# 3. 足球与篮球体育赛事关键词（大幅扩充国内外足球转播大台）
FOOTBALL_BASKETBALL_KEYWORDS = [
    "CCTV-5", "CCTV5", "体育", "足球", "篮球", "NBA", "英超", "西甲", "意甲", "德甲", "法甲", "欧冠", "中超", "CBA", "咪咕",
    "五星体育", "广东体育", "北京体育", "劲爆体育", "天津体育", "纬来体育", "爱尔达", "博斯",
    "Soccer", "Football", "Premier League", "LaLiga", "Serie A", "Bundesliga", "Champions", "FIFA",
    "NOW Sports", "beIN", "ESPN", "FOX Sports", "Sky Sports", "TNT Sports", "DAZN", "ELEVEN", "SuperSport", "Setanta", "Sport TV"
]

# 4. 排除非足篮球项目及购物/宗教/广播杂台
EXCLUDE_KEYWORDS = [
    "高尔夫", "网球", "围棋", "台球", "钓鱼", "搏击", "武术", "电竞", "游戏", "棋牌", "赛马", "赛车", "板球", "橄榄球", "棒球", "冰球",
    "Golf", "Tennis", "Cricket", "Racing", "Moto", "WWE", "UFC", "Poker", "Chess", "Fishing", "Horse", "Rugby", "Baseball", "Hockey",
    "购物", "購物", "慈济", "慈濟", "大爱", "大愛", "佛", "好消息", "生命", "广播", "廣播", "电台", "電台"
]

# 5. 港澳台热门频道关键词
HK_TW_KEYWORDS = [
    "凤凰", "鳳凰", "翡翠", "明珠", "无线", "無綫", "TVB", "J2", "星空", "衛視中文", "卫视中文",
    "TVBS", "中天", "东森", "東森", "三立", "年代", "民视", "民視", "台视", "台視", "中视", "中視",
    "华视", "華視", "公视", "公視", "八大", "非凡", "寰宇", "壹电视", "壹電視", "澳亚", "澳視", "澳视",
    "莲花", "蓮花", "香港", "澳门", "澳門", "台湾", "台灣", "Now", "ViuTV", "HOY", "有线", "有線", "千禧", "美亚", "天映"
]

MAX_SOURCES_NORMAL = 3
MAX_SOURCES_SPORTS = 6  # 体育频道每台保留最快前 6 条线路，确保看球不卡顿

def fetch_m3u(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            text = resp.read().decode("utf-8", errors="ignore")
            print(f"成功拉取: {url} (长度: {len(text)})")
            return text
    except Exception as e:
        print(f"拉取失败 ({url}): {e}")
        return ""

def normalize_channel_name(name):
    name = name.strip()
    name = re.sub(r'CCTV-?5\+', 'CCTV-5+', name, flags=re.IGNORECASE)
    name = re.sub(r'CCTV-?5(?!\+)', 'CCTV-5', name, flags=re.IGNORECASE)
    trad_to_simp = {
        "鳳凰": "凤凰", "資訊": "资讯", "衛視": "卫视", "無綫": "无线", "新聞": "新闻",
        "東森": "东森", "財經": "财经", "綜合": "综合", "電影": "电影", "體育": "体育",
        "電視": "电视", "澳門": "澳门", "香港": "香港", "台灣": "台湾", "臺": "台",
        "亞": "亚", "視": "视", "華": "华", "經": "经", "劇": "剧", "樂": "乐"
    }
    for k, v in trad_to_simp.items():
        name = name.replace(k, v)
    name = re.sub(r'\[.*?\]|\(.*?\)|高清|HD|FHD|4K|超清|标清|备用|粤语|国语|\d+M|\d+P', '', name, flags=re.IGNORECASE).strip()
    return name

def classify_channel(extinf, is_primary=True, is_sports_feed=False):
    group_match = re.search(r'group-title="([^"]+)"', extinf)
    group_name = group_match.group(1) if group_match else ""
    raw_name = extinf.split(",")[-1].strip()
    clean_name = normalize_channel_name(raw_name)

    if not clean_name or "更新时间" in raw_name:
        return None

    # 排除无关项目及电影杂台
    if any(ex.lower() in clean_name.lower() for ex in EXCLUDE_KEYWORDS):
        return None
    if ("电影" in group_name or "剧场" in group_name) and not any(hk in clean_name for hk in ["天映", "美亚", "东森", "卫视", "龙祥", "靖天"]):
        return None

    logo_match = re.search(r'tvg-logo="([^"]+)"', extinf)
    logo_str = f' tvg-logo="{logo_match.group(1)}"' if logo_match else ''

    # 规则 A：足篮球体育频道
    is_sports = is_sports_feed or ("体育" in group_name) or any(kw.lower() in clean_name.lower() for kw in FOOTBALL_BASKETBALL_KEYWORDS)
    if is_sports:
        if clean_name in ["CCTV-5", "CCTV-5+"]:
            return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="📺央视频道",{clean_name}'
        return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="🏀体育频道",{clean_name}'

    # 规则 B：港澳台频道
    is_hktw = ("港" in group_name or "澳" in group_name or "台" in group_name) or any(kw.lower() in clean_name.lower() for kw in HK_TW_KEYWORDS)
    if is_hktw:
        return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="🌊港·澳·台",{clean_name}'

    # 规则 C：央视频道（仅从主源保留）
    if is_primary and "央视频道" in group_name:
        return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="📺央视频道",{clean_name}'

    # 规则 D：热门省级卫视
    for sat in KEEP_SATELLITE_CHANNELS:
        if sat == clean_name or (sat in clean_name and len(clean_name) <= 6):
            return f'#EXTINF:-1 tvg-name="{sat}"{logo_str} group-title="📡卫视频道",{sat}'

    return None

def test_stream(item):
    extinf, url = item
    start = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "okhttp/4.10.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status == 200 or resp.status == 206:
                chunk = resp.read(256)
                if len(chunk) > 0:
                    latency = round(time.time() - start, 3)
                    return (latency, extinf, url)
    except Exception:
        pass
    return None

def main():
    candidates = []
    seen_urls = set()

    print("1. 正在拉取主直播源...")
    raw_primary = fetch_m3u(PRIMARY_SOURCE_URL)
    epg_url = "https://gh-proxy.com" + RAW_HOST + "/Guovin/iptv-api/refs/heads/master/output/epg/epg.gz"
    header = f'#EXTM3U x-tvg-url="{epg_url}"'
    
    lines = [l.strip() for l in raw_primary.splitlines() if l.strip()]
    for i in range(len(lines)):
        if lines[i].startswith("#EXTINF:") and i + 1 < len(lines) and lines[i+1].startswith("http"):
            url = lines[i+1]
            if url not in seen_urls:
                new_ext = classify_channel(lines[i], is_primary=True)
                if new_ext:
                    candidates.append((new_ext, url))
                    seen_urls.add(url)

    print("2. 正在从多路补充源抓取足球/篮球赛事台与港澳台...")
    for extra_url in EXTRA_SOURCES:
        is_sports_feed = ("sports.m3u" in extra_url)
        raw_extra = fetch_m3u(extra_url)
        e_lines = [l.strip() for l in raw_extra.splitlines() if l.strip()]
        for i in range(len(e_lines)):
            if e_lines[i].startswith("#EXTINF:") and i + 1 < len(e_lines) and e_lines[i+1].startswith("http"):
                url = e_lines[i+1]
                if url not in seen_urls:
                    new_ext = classify_channel(e_lines[i], is_primary=False, is_sports_feed=is_sports_feed)
                    if new_ext:
                        candidates.append((new_ext, url))
                        seen_urls.add(url)

    print(f"筛选去重后共 {len(candidates)} 条待测源，开始并发测速...")
    valid_results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=45) as executor:
        for res in executor.map(test_stream, candidates):
            if res is not None:
                valid_results.append(res)

    grouped = {}
    for latency, extinf, url in valid_results:
        g_match = re.search(r'group-title="([^"]+)"', extinf)
        group = g_match.group(1) if g_match else "其他"
        name = extinf.split(",")[-1].strip()
        key = (group, name)
        if key not in grouped:
            grouped[key] = []
        grouped[key].append((latency, extinf, url))

    group_priority = {"📺央视频道": 1, "📡卫视频道": 2, "🏀体育频道": 3, "🌊港·澳·台": 4}
    hktw_priority = ["凤凰中文", "凤凰资讯", "凤凰香港", "翡翠", "明珠", "星空", "TVBS", "中天", "东森", "三立", "无线"]
    sports_priority = ["风云足球", "广东体育", "五星体育", "北京体育", "劲爆体育", "爱尔达", "纬来体育", "beIN", "Sky Sports", "DAZN", "ESPN"]

    def channel_sort_key(key):
        group, name = key
        g_rank = group_priority.get(group, 99)
        if group == "📡卫视频道":
            n_rank = KEEP_SATELLITE_CHANNELS.index(name) if name in KEEP_SATELLITE_CHANNELS else 999
        elif group == "📺央视频道":
            num_match = re.search(r'CCTV-(\d+)', name)
            n_rank = int(num_match.group(1)) if num_match else 99
        elif group == "🏀体育频道":
            n_rank = next((i for i, kw in enumerate(sports_priority) if kw.lower() in name.lower()), 99)
        elif group == "🌊港·澳·台":
            n_rank = next((i for i, kw in enumerate(hktw_priority) if kw in name), 99)
        else:
            n_rank = 0
        return (g_rank, n_rank, name)

    sorted_keys = sorted(grouped.keys(), key=channel_sort_key)

    tz_bj = timezone(timedelta(hours=8))
    now_str = datetime.now(tz_bj).strftime("%Y-%m-%d %H:%M")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(header + "\n")
        if sorted_keys:
            first_url = sorted(grouped[sorted_keys[0]], key=lambda x: x[0])[0][2]
            f.write(f'#EXTINF:-1 group-title="🕘更新时间",北京时间 {now_str}\n{first_url}\n')

        total_kept = 0
        for key in sorted_keys:
            group, name = key
            limit = MAX_SOURCES_SPORTS if group == "🏀体育频道" else MAX_SOURCES_NORMAL
            best_sources = sorted(grouped[key], key=lambda x: x[0])[:limit]
            for latency, extinf, url in best_sources:
                f.write(f"{extinf}\n{url}\n")
                total_kept += 1

    print(f"全部完成！测通 {len(valid_results)} 条，优选保留 {total_kept} 条最快可用源。")

if __name__ == "__main__":
    main()
