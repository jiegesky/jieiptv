import urllib.request
import concurrent.futures
import time
import re
from datetime import datetime, timezone, timedelta

# 1. 完整无截断的主直播源与补充源地址（注意开头必须是 raw.）
RAW_HOST = "https://raw.githubusercontent.com"
PRIMARY_SOURCE_URL = RAW_HOST + "/Guovin/iptv-api/gd/output/ipv4/result.m3u"

EXTRA_SOURCES = [
    RAW_HOST + "/fanmingming/live/main/tv/m3u/ipv6.m3u",
    RAW_HOST + "/YueChan/Live/main/APTV.m3u",
    RAW_HOST + "/ssili126/tv/main/itvlist.m3u",
    RAW_HOST + "/YanG-1989/m3u/main/Gather.m3u"
]

OUTPUT_FILE = "live.m3u"
TIMEOUT = 8

# 2. 热门省级卫视精选（仅保留这 12 个热门大省卫视，按热度排序）
KEEP_SATELLITE_CHANNELS = [
    "湖南卫视", "浙江卫视", "江苏卫视", "东方卫视",
    "北京卫视", "广东卫视", "深圳卫视", "山东卫视",
    "安徽卫视", "湖北卫视", "四川卫视", "天津卫视"
]

# 3. 足篮球体育赛事关键词
FOOTBALL_BASKETBALL_KEYWORDS = [
    "CCTV-5", "CCTV5", "体育", "足球", "篮球", "NBA", "英超", "西甲", "欧冠", "中超", "CBA", "纬来体育", "爱尔达", "beIN", "ESPN"
]

# 4. 排除非足篮球项目
EXCLUDE_SPORTS_KEYWORDS = [
    "高尔夫", "网球", "围棋", "台球", "钓鱼", "搏击", "武术", "电竞", "游戏", "棋牌", "赛马"
]

MAX_SOURCES_NORMAL = 3
MAX_SOURCES_SPORTS = 5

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
    name = re.sub(r'\[.*?\]|\(.*?\)|高清|HD|4K|超清|标清|备用|\d+M', '', name, flags=re.IGNORECASE).strip()
    return name

def classify_channel(extinf, is_primary=True):
    group_match = re.search(r'group-title="([^"]+)"', extinf)
    group_name = group_match.group(1) if group_match else ""
    raw_name = extinf.split(",")[-1].strip()
    clean_name = normalize_channel_name(raw_name)

    if not clean_name or "更新时间" in raw_name:
        return None

    if "电影" in group_name or "电影" in clean_name or any(ex in clean_name for ex in EXCLUDE_SPORTS_KEYWORDS):
        return None

    logo_match = re.search(r'tvg-logo="([^"]+)"', extinf)
    logo_str = f' tvg-logo="{logo_match.group(1)}"' if logo_match else ''

    # 规则 A：足篮球体育频道
    is_sports = ("体育" in group_name) or any(kw.lower() in clean_name.lower() for kw in FOOTBALL_BASKETBALL_KEYWORDS)
    if is_sports:
        if clean_name in ["CCTV-5", "CCTV-5+"]:
            return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="📺央视频道",{clean_name}'
        return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="🏀体育频道",{clean_name}'

    # 规则 B：仅主源保留央视频道与港澳台
    if is_primary:
        if "央视频道" in group_name:
            return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="📺央视频道",{clean_name}'
        if "港" in group_name or "澳" in group_name or "台" in group_name:
            return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="🌊港·澳·台",{clean_name}'

    # 规则 C：热门省级卫视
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

    print("2. 正在从多路补充源抓取足篮球赛事与高速备用线...")
    for extra_url in EXTRA_SOURCES:
        raw_extra = fetch_m3u(extra_url)
        e_lines = [l.strip() for l in raw_extra.splitlines() if l.strip()]
        for i in range(len(e_lines)):
            if e_lines[i].startswith("#EXTINF:") and i + 1 < len(e_lines) and e_lines[i+1].startswith("http"):
                url = e_lines[i+1]
                if url not in seen_urls:
                    new_ext = classify_channel(e_lines[i], is_primary=False)
                    if new_ext:
                        candidates.append((new_ext, url))
                        seen_urls.add(url)

    print(f"筛选去重后共 {len(candidates)} 条待测源，开始并发测速...")
    valid_results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=30) as executor:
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
    
    def channel_sort_key(key):
        group, name = key
        g_rank = group_priority.get(group, 99)
        if group == "📡卫视频道":
            n_rank = KEEP_SATELLITE_CHANNELS.index(name) if name in KEEP_SATELLITE_CHANNELS else 999
        elif group == "📺央视频道":
            num_match = re.search(r'CCTV-(\d+)', name)
            n_rank = int(num_match.group(1)) if num_match else 99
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
