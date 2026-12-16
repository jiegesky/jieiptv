# JIEGEX-IPTV

面向电视、电视盒子及影视仓、UZ 等播放器维护的 IPv4 优先公开直播源列表。项目只维护 M3U 播放源，不提供网页播放器；请在你使用的播放器中导入下方地址。

## 播放列表

- 主列表：`https://raw.githubusercontent.com/jiegex/jieiptv/main/JIEGEX-IPTV.m3u`
- 兼容旧地址：`https://raw.githubusercontent.com/jiegex/jieiptv/main/live.m3u`
- jsDelivr 镜像：`https://cdn.jsdelivr.net/gh/jiegex/jieiptv@main/JIEGEX-IPTV.m3u`

镜像可能有缓存延迟，自动更新后不一定立即同步。

## 频道顺序

1. 央视频道
2. 卫视频道
3. 港澳台频道（含香港31台）
4. 体育频道
5. 篮球直播
6. 足球频道
7. 河南地方频道（保留河南都市、河南梨园；河南卫视归入卫视频道）

## 自动更新与测速

GitHub Actions 定时执行：

- IPv4 主源优先，主源不可用时尝试备用公开源。
- 并发抓取播放列表，减少网络等待。
- 并发检测直播地址响应，并对 HLS 地址检查首个媒体分片。
- 按响应耗时优选，每频道保留有限备用地址。
- 有效频道数量低于阈值时触发熔断，不覆盖上一版可用列表。
- 只生成 `JIEGEX-IPTV.m3u`。

## 说明

测速只能筛除明显失效或响应很慢的地址，不能保证某个直播源在所有运营商、地区和时段都不卡。直播卡顿还受源站带宽、线路拥塞、码率、播放器解码能力和电视网络连接影响。

仅收录公开可访问的直播地址；请遵守来源站点的使用条款及频道版权要求。
