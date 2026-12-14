import urllib.request
import concurrent.futures
import time
import re
from datetime import datetime, timezone, timedelta

# 1. 主直播源（你提供的 Guovin 源）
PRIMARY_SOURCE_URL = "https://githubusercontent.com"

# 2. 多路开源补充直播源（用于补充足球/篮球赛事台，以及为热门频道提供更快备用线路）
EXTRA_SOURCES = [
    "https://githubusercontent.com",
    "https://githubusercontent.com",
    "https://githubusercontent.com",
    "https://githubusercontent.com"
]

OUTPUT_FILE = "live.m3u"
TIMEOUT = 6  # 单个频道检测超时时间（秒）

# 3. 核心保留分组（彻底去掉电影频道与杂项）
MAIN_GROUPS = [
    "央视频道",
    "港·澳·台"
]

# 4. 热门省级卫视精选（仅保留这 12 个热门大省卫视，按热度排序）
KEEP_SATELLITE_CHANNELS = [
    "湖南卫视", "浙江卫视", "江苏卫视", "东方卫视",
    "北京卫视", "广东卫视", "深圳卫视", "山东卫视",
    "安徽卫视", "湖北卫视", "四川卫视", "天津卫视"
]

# 5. 足篮球体育赛事关键词（从所有源中精准捞取足球、篮球频道）
FOOTBALL_BASKETBALL_KEYWORDS = [
    "CCTV-5", "CCTV5", "体育", "足球", "篮球", "NBA", "英超", "西甲", "欧冠", "中超", "CBA", "纬来体育", "爱尔达", "beIN", "ESPN"
]

# 6. 排除非足篮球项目
EXCLUDE_SPORTS_KEYWORDS = [
    "高尔夫", "网球", "围棋", "台球", "钓鱼", "搏击", "武术", "电竞", "游戏", "棋牌", "赛马"
]

# 每个普通频道保留最快前 3 条，体育频道保留最快前 5 条（防止重大比赛线路拥堵）
MAX_SOURCES_NORMAL = 3
MAX_SOURCES_SPORTS = 5

def fetch_m3u(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "okhttp/4.10.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"拉取失败 ({url}): {e}")
        return ""

def normalize_channel_name(name):
    """统一频道名称，使不同来源的同一频道自动合并排序"""
    name = name.strip()
    name = re.sub(r'CCTV-?5\+', 'CCTV-5+', name, flags=re.IGNORECASE)
    name = re.sub(r'CCTV-?5(?!\+)', 'CCTV-5', name, flags=re.IGNORECASE)
    name = re.sub(r'\[.*?\]|\(.*?\)|高清|HD|4K|超清|标清|备用|\d+M', '', name, flags=re.IGNORECASE).strip()
    return name

def classify_channel(extinf, is_primary=True):
    """过滤并归类频道，返回标准化后的 EXTINF 行；不符合要求返回 None"""
    group_match = re.search(r'group-title="([^"]+)"', extinf)
    group_name = group_match.group(1) if group_match else ""
    raw_name = extinf.split(",")[-1].strip()
    clean_name = normalize_channel_name(raw_name)

    if not clean_name or "更新时间" in raw_name:
        return None

    # 排除电影及非足篮球项目
    if "电影" in group_name or "电影" in clean_name or any(ex in clean_name for ex in EXCLUDE_SPORTS_KEYWORDS):
        return None

    logo_match = re.search(r'tvg-logo="([^"]+)"', extinf)
    logo_str = f' tvg-logo="{logo_match.group(1)}"' if logo_match else ''

    # 规则 A：足篮球体育频道（主源与补充源全部捞取，统一归入 🏀体育频道）
    is_sports = ("体育" in group_name) or any(kw.lower() in clean_name.lower() for kw in FOOTBALL_BASKETBALL_KEYWORDS)
    if is_sports:
        # CCTV-5 / CCTV-5+ 保留在央视频道，其余足篮球台全部放入体育频道
        if clean_name in ["CCTV-5", "CCTV-5+"]:
            return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="📺央视频道",{clean_name}'
        return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="🏀体育频道",{clean_name}'

    # 规则 B：仅主源保留央视频道与港澳台（避免补充源引入过多杂乱重复台）
    if is_primary:
        if "央视频道" in group_name:
            return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="📺央视频道",{clean_name}'
        if "港" in group_name or "澳" in group_name or "台" in group_name:
            return f'#EXTINF:-1 tvg-name="{clean_name}"{logo_str} group-title="🌊港·澳·台",{clean_name}'

    # 规则 C：热门省级卫视（主源与补充源均可提供更快线路）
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
            if resp.status == 200:
                chunk = resp.read(512).decode("utf-8", errors="ignore")
                # 验证返回的是有效的流媒体数据而非错误网页
                if "#EXTM3U" in chunk or ".ts" in chunk or len(chunk) > 100:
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
    header = '#EXTM3U x-tvg-url="https://gh-proxy.com"'
    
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

    # 按 (分组, 频道名) 聚合所有可用线路
    grouped = {}
    for latency, extinf, url in valid_results:
        g_match = re.search(r'group-title="([^"]+)"', extinf)
        group = g_match.group(1) if g_match else "其他"
        name = extinf.split(",")[-1].strip()
        key = (group, name)
        if key not in grouped:
            grouped[key] = []
        grouped[key].append((latency, extinf, url))

    # 设定大分组的展示顺序
    group_priority = {"📺央视频道": 1, "📡卫视频道": 2, "🏀体育频道": 3, "🌊港·澳·台": 4}
    
    def channel_sort_key(key):
        group, name = key
        g_rank = group_priority.get(group, 99)
        if group == "📡卫视频道":
            n_rank = KEEP_SATELLITE_CHANNELS.index(name) if name in KEEP_SATELLITE_CHANNELS else 999
        elif group == "📺央视频道":
            # 提取 CCTV 数字按顺序排列
            num_match = re.search(r'CCTV-(\d+)', name)
            n_rank = int(num_match.group(1)) if num_match else 99
        else:
            n_rank = 0
        return (g_rank, n_rank, name)

    sorted_keys = sorted(grouped.keys(), key=channel_sort_key)

    # 生成东京/北京时间更新时间标签
    tz_jst = timezone(timedelta(hours=9))
    now_str = datetime.now(tz_jst).strftime("%Y-%m-%d %H:%M")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(header + "\n")
        # 写入最新更新时间提示，方便你在 UZN 里确认是否已更新
        if sorted_keys:
            first_url = sorted(grouped[sorted_keys[0]], key=lambda x: x[0])[0][2]
            f.write(f'#EXTINF:-1 group-title="🕘更新时间",更新于 {now_str}\n{first_url}\n')

        total_kept = 0
        for key in sorted_keys:
            group, name = key
            limit = MAX_SOURCES_SPORTS if group == "🏀体育频道" else MAX_SOURCES_NORMAL
            # 按响应延迟从快到慢排序，最快的排在第一个（实现秒播）
            best_sources = sorted(grouped[key], key=lambda x: x[0])[:limit]
            for latency, extinf, url in best_sources:
                f.write(f"{extinf}\n{url}\n")
                total_kept += 1

    print(f"全部完成！测通 {len(valid_results)} 条，优选保留 {total_kept} 条最快可用源。")

if __name__ == "__main__":
    main()
