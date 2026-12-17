# JIEGEX-IPTV

<p align="center"><strong>面向电视、电视盒子与兼容 M3U 播放器的公开直播源列表</strong></p>

本仓库维护直播与体育 M3U 数据。配套 JIEGEX-VELA 客户端提供浏览器、Windows 和 Android 入口；本仓库本身不托管网页播放器或视频内容。

## 官方 Cloudflare 短订阅地址

| 用途 | 正式地址 | 说明 |
| --- | --- | --- |
| **直播总源** | https://velatv.jiegex.workers.dev/live.m3u | 主直播列表 |
| **体育赛事源** | https://velatv.jiegex.workers.dev/sports.m3u | 体育与赛事专属列表 |
| **影视源目录** | https://vela.jiegex.workers.dev/vod.json | 配套 VELA 服务提供的 VOD JSON 服务商目录，不是本仓库的 M3U 文件 |

建议播放器使用以上 Cloudflare 正式短地址。旧 raw GitHub / jsDelivr 直链不再作为文档推荐入口；短地址由 Cloudflare Worker 转发至本仓库维护的上游播放列表。

## 五大四字直播分类

| 分类 | 内容 |
| --- | --- |
| **📺 央视频道** | CCTV 等中央电视台频道 |
| **📡 卫视频道** | 各省级卫视及指定地方频道 |
| **🌏 港澳频道** | 港澳台及相关中文频道 |
| **🏅 体育频道** | 常规体育频道 |
| **⚽ 赛事直播** | 足球、篮球及专项赛事直播 |

体育赛事另有独立 sports.m3u 入口；综合列表也可聚合体育内容。

## 自动更新与质量保护

GitHub Actions 定时更新并验证播放列表：并发获取公开上游、检查频道 URL/HLS 播放列表和媒体分片、过滤明显错误页和损坏数据、按检测结果整理备用线路，并在有效数据低于保护阈值时保留上一版可用列表。播放列表写入 # JIEGEX-UPDATED: YYYY-MM-DD HH:mm 更新时间元数据。

测速和格式检查不能保证所有频道在每个地区、运营商和时段均可播放。

## 与 JIEGEX-VELA 的八大内容专区

配套客户端提供八大内容入口：电视直播、体育赛事、电影、电视剧、综艺、动漫、短剧和 YouTube；“我的网盘”是独立个人媒体入口。

- 直播总源：https://velatv.jiegex.workers.dev/live.m3u
- 体育赛事源：https://velatv.jiegex.workers.dev/sports.m3u
- 影视源目录：https://vela.jiegex.workers.dev/vod.json

VOD JSON 是服务商元数据目录；影片海报墙由配套 VELA 的每日目录数据提供。目录收录不等于服务商接口或媒体链接已逐条验证可播。

## X220 + OpenList 家庭媒体中心

JIEGEX-VELA 可与 Lenovo ThinkPad X220 + OpenList 媒体中心配合：

1. 在 X220 的 Windows 环境运行 OpenList，并配置经授权的网盘/本地存储挂载。
2. 在 VELA“我的网盘”入口中按部署情况连接 OpenList API 或 WebDAV；Android 原生端提供 WebDAV 接入。
3. 使用实际局域网主机地址、端口和挂载路径。Token、密码及私有管理地址不要提交到本公开仓库。
4. 云盘挂载和第三方账号认证由 OpenList 服务端负责；本仓库只维护公开直播/体育列表。

## 使用说明

1. 在电视、电视盒子或兼容播放器中选择 M3U / 网络订阅源。
2. 粘贴直播总源或体育赛事源正式短地址。
3. 保存并刷新列表。

## 版权与使用声明

本项目仅整理公开可访问的播放列表地址，不存储或提供视频内容。请遵守来源站点的使用条款及当地法律法规及频道版权要求。
