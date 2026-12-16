# JIEGEX-IPTV

面向电视、电视盒子和国内网络环境维护的 IPv4 优先公开直播源列表。

## 播放列表

- 主列表：`https://raw.githubusercontent.com/jiegex/jieiptv/main/JIEGEX-IPTV.m3u`
- 兼容旧地址：`https://raw.githubusercontent.com/jiegex/jieiptv/main/live.m3u`

建议先使用主列表；如果电视播放器对 GitHub Raw 访问不稳定，可在播放器支持的情况下改用 jsDelivr 镜像：

`https://cdn.jsdelivr.net/gh/jiegex/jieiptv@main/JIEGEX-IPTV.m3u`

镜像可能有缓存延迟，自动更新后不一定立即同步。

## 频道分类

1. 央视频道
2. 卫视频道
3. 足球频道
4. 篮球频道
5. 港澳台频道
6. 地方频道（每省只保留一个主频道）

## 自动更新与测速

GitHub Actions 定时执行：

- IPv4 主源优先，主源不可用时尝试备用公开源。
- 并发抓取播放列表，避免逐个等待网络超时。
- 并发检测直播地址响应，并对 HLS 地址检查首个媒体分片。
- 按响应耗时优选，每频道保留有限备用地址，减少电视端列表体积。
- 有效频道数量低于阈值时触发熔断，不覆盖上一版可用列表。
- 只生成 `JIEGEX-IPTV.m3u`，不再维护旧版输出文件。

## 说明

测速只能筛除明显失效或响应很慢的地址，不能保证某个直播源在所有运营商、地区和时段都不卡。直播卡顿还受源站带宽、线路拥塞、码率、播放器解码能力和电视网络连接影响。优先选择稳定、低码率或有本地 CDN 的合法公开频道源。

仅收录公开可访问的直播地址；请遵守来源站点的使用条款及频道版权要求。


## 验证状态

Pull Request 会自动执行 Python 编译检查与频道规则单元测试；直播源实测需在 Actions 中手动运行更新工作流。
