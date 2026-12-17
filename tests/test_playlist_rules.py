import unittest
from pathlib import Path

import check


class PlaylistRulesTest(unittest.TestCase):
    # Static aliases are checked against their canonical source files.
    def test_legacy_playlist_is_identical_to_canonical_five_group_list(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(
            (root / "live.m3u").read_text(encoding="utf-8"),
            (root / "JIEGEX-IPTV.m3u").read_text(encoding="utf-8"),
        )

    def test_sports_alias_is_identical_to_vela_sports_source(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(
            (root / "sports.m3u").read_bytes(),
            (root / "VELA-SPORTS.m3u").read_bytes(),
        )
        self.assertTrue((root / "sports.m3u").read_bytes().startswith(b"#EXTM3U"))

    def test_cctv5_plus_normalization(self):
        self.assertEqual(check.clean_name("CCTV5+高清"), "CCTV-5+")

    def test_satellite_classification(self):
        self.assertIn('group-title="📡 卫视频道"', check.classify(
            '#EXTINF:-1 group-title="卫视",湖南卫视', is_primary=True
        ))

    def test_football_has_separate_group(self):
        self.assertIn('group-title="⚽ 赛事直播"', check.classify(
            '#EXTINF:-1 group-title="体育",英超赛事'
        ))

    def test_cctv5_and_cctv5_plus_are_in_sports_group(self):
        self.assertIn('group-title="🏅 体育频道"', check.classify(
            '#EXTINF:-1 group-title="体育",CCTV5'
        ))
        self.assertIn('group-title="🏅 体育频道"', check.classify(
            '#EXTINF:-1 group-title="体育",CCTV-5+'
        ))

    def test_cctv5_channels_are_duplicated_into_central_without_removing_sports(self):
        original_5 = (10, '#EXTINF:-1 tvg-name="CCTV-5" group-title="🏅 体育频道",CCTV-5', "https://example.com/cctv5.m3u8")
        original_5_plus = (20, '#EXTINF:-1 tvg-name="CCTV-5+" group-title="🏅 体育频道",CCTV-5+', "https://example.com/cctv5plus.m3u8")
        groups = {
            ("🏅 体育频道", "CCTV-5"): [original_5],
            ("🏅 体育频道", "CCTV-5+"): [original_5_plus],
        }

        check.add_cctv5_central_entries(groups)

        self.assertEqual(groups[("🏅 体育频道", "CCTV-5")], [original_5])
        self.assertEqual(groups[("🏅 体育频道", "CCTV-5+")], [original_5_plus])
        self.assertIn('group-title="📺 央视频道"', groups[("📺 央视频道", "CCTV-5")][0][1])
        self.assertIn('group-title="📺 央视频道"', groups[("📺 央视频道", "CCTV-5+")][0][1])
        self.assertEqual(groups[("📺 央视频道", "CCTV-5")][0][2], original_5[2])
        self.assertEqual(groups[("📺 央视频道", "CCTV-5+")][0][2], original_5_plus[2])

    def test_canonical_playlist_contains_both_cctv5_channels_in_both_groups(self):
        root = Path(__file__).resolve().parents[1]
        playlist = (root / "JIEGEX-IPTV.m3u").read_text(encoding="utf-8")
        for channel in ("CCTV-5", "CCTV-5+"):
            central = f'group-title="📺 央视频道",{channel}'
            sports = f'group-title="🏅 体育频道",{channel}'
            self.assertIn(central, playlist)
            self.assertIn(sports, playlist)
        self.assertLess(
            playlist.index('group-title="📺 央视频道",CCTV-5'),
            playlist.index('group-title="📺 央视频道",CCTV-5+')
        )
        self.assertLess(
            playlist.index('group-title="📺 央视频道",CCTV-5+'),
            playlist.index('group-title="📺 央视频道",CCTV-6')
        )

    def test_guangdong_sports_is_not_football(self):
        self.assertIn('group-title="🏅 体育频道"', check.classify(
            '#EXTINF:-1 group-title="足球",广东体育'
        ))

    def test_cgtn_foreign_language_channels_are_excluded(self):
        for name in ("CGTN阿语", "CGTN法语", "CGTN西语", "CGTN英语"):
            self.assertIsNone(check.classify(
                f'#EXTINF:-1 group-title="央视频道",{name}'
            ))

    def test_basketball_joins_events_group(self):
        self.assertIn('group-title="⚽ 赛事直播"', check.classify(
            '#EXTINF:-1 group-title="体育",NBA赛事'
        ))

    def test_only_requested_henan_local_channels_are_kept(self):
        self.assertIn('group-title="📡 卫视频道"', check.classify(
            '#EXTINF:-1 group-title="地方",河南梨园频道'
        ))
        self.assertIsNone(check.classify(
            '#EXTINF:-1 group-title="地方",郑州新闻频道'
        ))

    def test_hong_kong_31_is_kept(self):
        self.assertIn('group-title="🌏 港澳频道"', check.classify(
            '#EXTINF:-1 group-title="港台",香港31台'
        ))

    def test_hong_kong_taiwan_group(self):
        self.assertIn('group-title="🌏 港澳频道"', check.classify(
            '#EXTINF:-1 group-title="港台",翡翠台'
        ))

    def test_local_station_is_classified(self):
        self.assertIn('group-title="📡 卫视频道"', check.classify(
            '#EXTINF:-1 group-title="地方",河南都市频道'
        ))

    def test_excluded_channel_is_filtered(self):
        self.assertIsNone(check.classify(
            '#EXTINF:-1 group-title="港台",日本NHK'
        ))

    def test_hls_master_selects_lowest_bandwidth_variant(self):
        body = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=2500000
high/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=650000
low/index.m3u8
"""
        self.assertEqual(
            check.parse_hls_target(body, "https://example.com/root.m3u8"),
            ("playlist", "https://example.com/low/index.m3u8")
        )

    def test_hls_media_playlist_selects_latest_segment(self):
        body = """#EXTM3U
#EXTINF:6,
old.ts
#EXTINF:6,
new.ts
"""
        self.assertEqual(
            check.parse_hls_target(body, "https://example.com/live/index.m3u8"),
            ("segment", "https://example.com/live/new.ts")
        )

    def test_rejects_html_as_stream_payload(self):
        self.assertFalse(check.is_media_payload(
            b"<html><body>404 not found</body></html>", "https://example.com/live.ts"
        ))

    def test_accepts_valid_mpeg_ts_payload(self):
        data = bytearray(564)
        for offset in (0, 188, 376):
            data[offset] = 0x47
        self.assertTrue(check.is_media_payload(bytes(data), "https://example.com/live.ts"))

    def test_rthk_31_and_32_aliases(self):
        self.assertEqual(check.clean_name("RTHK 31"), "香港31台")
        self.assertEqual(check.clean_name("RTHK 32"), "香港32台")
        self.assertIn('group-title="🌏 港澳频道"', check.classify(
            '#EXTINF:-1 group-title="港台",香港32台'
        ))

    def test_news_channels_are_in_hong_kong_group(self):
        self.assertIn('group-title="🌏 港澳频道"', check.classify(
            '#EXTINF:-1 group-title="港台",无线新闻台'
        ))

    def test_regional_news_and_sports_channels_use_expected_groups(self):
        self.assertIn('group-title="🌏 港澳频道"', check.classify(
            '#EXTINF:-1 group-title="港台",东森新闻'
        ))
        self.assertIn('group-title="🌏 港澳频道"', check.classify(
            '#EXTINF:-1 group-title="港台",纬来综合'
        ))
        self.assertIn('group-title="🏅 体育频道"', check.classify(
            '#EXTINF:-1 group-title="体育",Now Sports'
        ))
        self.assertIn('group-title="🏅 体育频道"', check.classify(
            '#EXTINF:-1 group-title="足球",广东体育'
        ))
        self.assertIn('group-title="⚽ 赛事直播"', check.classify(
            '#EXTINF:-1 group-title="篮球",NBA赛事'
        ))

    def test_hbo_premium_is_not_auto_imported(self):
        self.assertIsNone(check.classify(
            '#EXTINF:-1 group-title="电影",HBO Hits'
        ))


if __name__ == "__main__":
    unittest.main()
