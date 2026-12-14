import urllib.request
import urllib.parse
import concurrent.futures
import time
import re
import os
from datetime import datetime, timezone, timedelta

# ==================== 1. 自定义足球源合并区 ====================
CUSTOM_FOOTBALL_M3U_URLS = []
CUSTOM_FOOTBALL_STREAMS = []

# ==================== 2. 数据源与核心规则配置 ====================
RAW_HOST = "https://raw." + "githubusercontent.com"
LOGO_HOST = "https://live." + "fanmingming.cn/tv/"

PRIMARY_CANDIDATES = [
    RAW_HOST + "/Guovin/iptv-api/gd/output/ipv4/result.m3u",
    RAW_HOST + "/Guovin/iptv-api/master/output/ipv4/result.m3u",
    RAW_HOST + "/Guovin/iptv-api/gd/output/result.m3u"
]

EXTRA_SOURCES = [
    RAW_HOST + "/fanmingming/live/main/tv/m3u/ipv6.m3u",
    RAW_HOST + "/fanmingming/live/main/tv/m3u/global.m3u",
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
TIMEOUT = 6
MIN_VALID_CHANNELS = 30

KEEP_SATELLITES = [
    "湖南卫视", "浙江卫视", "河南卫视", "江苏卫视", "东方卫视",
    "北京卫视", "广东卫视", "深圳卫视", "山东卫视", "安徽卫视",
    "湖北卫视", "四川卫视", "天津卫视", "河北卫视", "山西卫视",
    "内蒙古卫视", "辽宁卫视", "吉林卫视", "黑龙江卫视", "东南卫视",
    "江西卫视", "广西卫视", "海南卫视", "重庆卫视", "贵州卫视",
    "云南卫视", "西藏卫视", "陕西卫视", "甘肃卫视", "青海卫视",
    "宁夏卫视", "新疆卫视", "兵团卫视"
]

FOOTBALL_KW = [
    "足球", "英超", "西甲", "意甲", "德甲", "法甲", "欧冠", "亚冠", "中超", "世界杯", "欧洲杯",
    "五星体育", "广东体育", "劲爆体育", "爱尔达", "VS", "vs", "Soccer", "Football", "Premier League",
    "LaLiga", "Serie A", "Bundesliga", "Champions", "FIFA", "NOW Sports", "beIN", "Sky Sports", "TNT Sports", "DAZN"
]

SPORTS_KW = [
    "CCTV-5", "CCTV5", "体育", "篮球", "NBA", "CBA", "北京体育", "天津体育", "纬来体育", "博斯", "ESPN", "FOX Sports", "咪咕"
]

KEEP_HKTW = [
    "凤凰卫视", "凤凰中文", "凤凰资讯", "香港卫视", "澳门卫视", "澳门莲花", "澳亚", "澳视",
    "翡翠", "明珠", "星河", "无线", "TVB", "J2", "星空", "卫视中文", "卫视电影", "卫视西片",
    "TVBS", "中天", "东森", "中视", "华视", "非凡", "寰宇", "壹电视", "Now", "ViuTV", "HOY", "有线",
    "千禧", "美亚", "天映", "华娱", "东风", "HBO", "Cinemax", "AXN", "Channel V", "V音乐", "音乐台",
    "MTV", "纬来电影", "纬来戏剧", "八大", "龙祥", "阳光卫视", "国家地理", "Discovery", "探索", "动物星球"
]

EXCLUDE_KW = [
    "凤凰香港", "凤凰电影", "凤凰美洲", "凤凰欧洲", "日本", "NHK", "富士", "朝日", "TBS", "东京", "日剧",
    "翡翠北美", "华丽翡翠", "翡翠1", "翡翠2", "三立", "年代", "民视", "民視",
    "高尔夫", "网球", "围棋", "台球", "钓鱼", "搏击", "武术", "电竞", "游戏", "棋牌", "赛马", "赛车",
    "板球", "橄榄球", "棒球", "冰球", "Golf", "Tennis", "Cricket", "Racing", "Moto", "WWE", "UFC",
    "购物", "購物", "慈济", "慈濟", "大爱", "大愛", "佛", "好消息", "生命", "广播", "廣播", "电台", "電台", "天气", "交通"
]

TRAD_MAP = str.maketrans(
    "鳳凰資訊衛視無綫新聞東森財經綜合電影體育電視澳門台灣臺亞視華經劇樂線龍風華娛樂千禧陽光探索動物蓮",
    "凤凰资讯卫视无线新闻东森财经综合电影体育电视澳门台湾台亚视华经剧乐线龙风华娱乐千禧阳光探索动物莲"
)
def clean_name(raw):
    name = raw.strip()
    if "vs" in name.lower():
        return re.sub(r'\[.*?\]', '', name).strip()
    name = name.translate(TRAD_MAP)
    name = re.sub(r'CCTV-?5\+', 'CCTV-5+', name, flags=re.I)
    name = re.sub(r'CCTV-?5(?!\+)', 'CCTV-5', name, flags=re.I)
    name = re.sub(r'\[.*?\]|\(.*?\)|高清|HD|FHD|4K|超清|标清|备用|粤语|国语|综合|\d+M|\d+P', '', name, flags=re.I).strip()
    alias = {
        "上海东方卫视": "东方卫视", "上海卫视": "东方卫视", "福建东南卫视": "东南卫视", "福建卫视": "东南卫视",
        "凤凰卫视中文": "凤凰中文", "凤凰中文台": "凤凰中文", "凤凰卫视资讯": "凤凰资讯", "凤凰资讯台": "凤凰资讯",
        "香港卫视综合": "香港卫视", "HKS": "香港卫视", "无线新闻": "无线新闻台", "TVB新闻": "无线新闻台",
        "华娱": "华娱卫视", "东风": "东风卫视", "星空": "星空卫视", "澳门卫视": "澳门卫视",
        "澳亚卫视": "澳亚卫视", "澳门莲花卫视": "澳门莲花卫视", "莲花卫视": "澳门莲花卫视"
    }
    if name in alias:
        return alias[name]
    if "星河" in name:
        return "TVB星河台"
    if "翡翠" in name and not any(x in name for x in ["北美", "华丽"]):
        return "翡翠台"
    if "明珠" in name:
        return "明珠台"
    if "channel v" in name.lower() or "v音乐" in name.lower():
        return "Channel [V] 音乐台"
    return name

def classify(extinf, is_primary=True, is_sports=False, force_fb=False):
    gm = re.search(r'group-title="([^"]+)"', extinf)
    group = gm.group(1) if gm else ""
    raw_name = extinf.split(",")[-1].strip()
    name = clean_name(raw_name)
    if not name or "更新时间" in raw_name or any(e.lower() in raw_name.lower() or e.lower() in name.lower() for e in EXCLUDE_KW):
        return None
    lm = re.search(r'tvg-logo="([^"]+)"', extinf)
    logo = lm.group(1) if lm else f"{LOGO_HOST}{name}.png"
    tag = lambda g: f'#EXTINF:-1 tvg-name="{name}" tvg-logo="{logo}" group-title="{g}",{name}'
    if force_fb or any(k.lower() in name.lower() for k in FOOTBALL_KW):
        return tag("⚽足球频道")
    if is_sports or "体育" in group or any(k.lower() in name.lower() for k in SPORTS_KW):
        return tag("📺央视频道") if name in ["CCTV-5", "CCTV-5+"] else tag("🏀体育频道")
    if any(k.lower() in name.lower() for k in KEEP_HKTW):
        return tag("🌊港·澳·台")
    if is_primary and "央视频道" in group:
        return tag("📺央视频道")
    if name in KEEP_SATELLITES:
        return f'#EXTINF:-1 tvg-name="{name}" tvg-logo="{LOGO_HOST}{name}.png" group-title="📡卫视频道",{name}'
    return None

HEADERS = {"User-Agent": "okhttp/4.10.0"}

def fetch_text(url, retries=2):
    for _ in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                text = r.read().decode("utf-8", errors="ignore")
                if "#EXTM3U" in text or "#EXTINF" in text:
                    return text
        except Exception:
            time.sleep(1)
    return ""

def verify_ts_segment(seg_url):
    try:
        req = urllib.request.Request(seg_url, headers={**HEADERS, "Range": "bytes=0-1023"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            if r.status in (200, 206):
                data = r.read(512)
                return len(data) >= 128 and b"<html" not in data.lower()
    except Exception:
        pass
    return False

def verify_stream(item, depth=0):
    extinf, url = item
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            if r.status not in (200, 206):
                return None
            final_url = r.geturl()
            raw_bytes = r.read(4096)
            if not raw_bytes or b"<html" in raw_bytes.lower() or b"<!doctype" in raw_bytes.lower():
                return None
            if not raw_bytes.lstrip().startswith(b"#EXTM3U"):
                return (round(time.time() - t0, 3), extinf, url) if len(raw_bytes) >= 512 else None
            lines = [l.strip() for l in raw_bytes.decode("utf-8", errors="ignore").splitlines() if l.strip() and not l.startswith("#")]
            if not lines:
                return None
            first_sub = urllib.parse.urljoin(final_url, lines[0])
            if ".m3u8" in first_sub.lower() and depth < 1:
                sub_res = verify_stream((extinf, first_sub), depth + 1)
                return (round(time.time() - t0, 3), extinf, url) if sub_res else None
            if verify_ts_segment(first_sub):
                return (round(time.time() - t0, 3), extinf, url)
    except Exception:
        pass
    return None

def parse_m3u(text, seen, out, **kw):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for i in range(len(lines) - 1):
        if lines[i].startswith("#EXTINF:") and lines[i+1].startswith("http") and lines[i+1] not in seen:
            res = classify(lines[i], **kw)
            if res:
                out.append((res, lines[i+1]))
                seen.add(lines[i+1])

def main():
    cands, seen = [], set()
    for n, u in CUSTOM_FOOTBALL_STREAMS:
        if u not in seen:
            cands.append((f'#EXTINF:-1 tvg-name="{n}" group-title="⚽足球频道",{n}', u))
            seen.add(u)
    for u in CUSTOM_FOOTBALL_M3U_URLS:
        parse_m3u(fetch_text(u), seen, cands, is_primary=False, force_fb=True)
    for p_url in PRIMARY_CANDIDATES:
        p_text = fetch_text(p_url)
        if p_text:
            parse_m3u(p_text, seen, cands, is_primary=True)
            break
    for u in EXTRA_SOURCES:
        parse_m3u(fetch_text(u), seen, cands, is_primary=False, is_sports=("sports.m3u" in u))

    print(f"收集 {len(cands)} 条候选源，开始真播测速...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as ex:
        valid = [r for r in ex.map(verify_stream, cands) if r]

    grouped = {}
    for lat, ext, url in valid:
        g = re.search(r'group-title="([^"]+)"', ext).group(1)
        grouped.setdefault((g, ext.split(",")[-1].strip()), []).append((lat, ext, url))

    if len(grouped) < MIN_VALID_CHANNELS and os.path.exists(OUTPUT_FILE):
        print(f"有效频道仅 {len(grouped)} 个，触发熔断保护，保留旧文件。")
        return

    gp = {"📺央视频道": 1, "📡卫视频道": 2, "⚽足球频道": 3, "🏀体育频道": 4, "🌊港·澳·台": 5}
    fp = ["VS", "vs", "风云足球", "广东体育", "五星体育", "劲爆体育", "爱尔达", "beIN", "Sky Sports", "DAZN"]
    hp = ["凤凰卫视", "凤凰中文", "凤凰资讯", "香港卫视", "澳门卫视", "澳亚卫视", "澳门莲花卫视", "翡翠台", "明珠台", "TVB星河台", "无线新闻台", "TVB8", "星空卫视", "华娱卫视", "东风卫视", "Channel [V]", "HBO", "Cinemax", "AXN", "卫视电影", "卫视西片", "TVBS", "中天", "东森", "天映", "美亚", "龙祥", "千禧", "国家地理", "Discovery", "动物星球"]

    def skey(k):
        g, n = k
        gr = gp.get(g, 99)
        if g == "📡卫视频道":
            nr = KEEP_SATELLITES.index(n) if n in KEEP_SATELLITES else 999
        elif g == "📺央视频道":
            m = re.search(r'CCTV-(\d+)', n)
            nr = int(m.group(1)) if m else 99
        elif g == "⚽足球频道":
            nr = next((i for i, kw in enumerate(fp) if kw in n), 99)
        elif g == "🌊港·澳·台":
            nr = next((i for i, kw in enumerate(hp) if kw in n), 99)
        else:
            nr = 0
        return (gr, nr, n)

    skeys = sorted(grouped.keys(), key=skey)
    now_bj = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    epg = "https://gh-proxy.com" + RAW_HOST + "/Guovin/iptv-api/refs/heads/master/output/epg/epg.gz"

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(f'#EXTM3U x-tvg-url="{epg}"\n')
        if skeys:
            u0 = sorted(grouped[skeys[0]], key=lambda x: x[0])[0][2]
            f.write(f'#EXTINF:-1 group-title="🕘更新时间",北京时间 {now_bj}\n{u0}\n')
        kept = 0
        for k in skeys:
            lim = 6 if k[0] in ["⚽足球频道", "🏀体育频道"] else 3
            for _, ext, url in sorted(grouped[k], key=lambda x: x[0])[:lim]:
                f.write(f"{ext}\n{url}\n")
                kept += 1
    print(f"完成: 真播通过 {len(valid)} 条, 保留 {kept} 条。")

if __name__ == "__main__":
    main()
    
