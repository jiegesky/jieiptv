import unittest

import check


class PlaylistRulesTest(unittest.TestCase):
    def test_cctv5_plus_normalization(self):
        self.assertEqual(check.clean_name("CCTV5+高清"), "CCTV-5+")

    def test_satellite_classification(self):
        self.assertIn('group-title="📡卫视频道"', check.classify(
            '#EXTINF:-1 group-title="卫视",湖南卫视', is_primary=True
        ))

    def test_football_has_separate_group(self):
        self.assertIn('group-title="⚽足球频道"', check.classify(
            '#EXTINF:-1 group-title="体育",英超赛事'
        ))

    def test_general_sports_has_separate_group(self):
        self.assertIn('group-title="🏀体育频道"', check.classify(
            '#EXTINF:-1 group-title="体育",CCTV5'
        ))

    def test_hong_kong_taiwan_group(self):
        self.assertIn('group-title="🌏港澳台频道"', check.classify(
            '#EXTINF:-1 group-title="港台",翡翠台'
        ))

    def test_henan_channels_join_satellite_group(self):
        for name in ("河南卫视", "河南都市", "河南梨园", "都市频道", "梨园频道"):
            with self.subTest(name=name):
                result = check.classify(
                    f'#EXTINF:-1 group-title="河南频道",{name}'
                )
                self.assertIn('group-title="📡卫视频道"', result)

    def test_other_henan_channels_are_removed(self):
        for name in ("河南民生", "河南新闻", "河南公共", "河南法治", "欢腾购物", "武术世界"):
            with self.subTest(name=name):
                self.assertIsNone(check.classify(
                    f'#EXTINF:-1 group-title="河南频道",{name}'
                ))

    def test_non_henan_local_station_is_removed(self):
        self.assertIsNone(check.classify(
            '#EXTINF:-1 group-title="地方",郑州新闻综合'
        ))

    def test_simple_henan_source_format_is_parsed(self):
        seen, candidates = set(), []
        check.parse_m3u(
            "河南频道,#genre#\n河南都市,http://example.test/live.m3u8",
            seen, candidates
        )
        self.assertEqual(len(candidates), 1)
        self.assertIn('group-title="📡卫视频道"', candidates[0][0])

    def test_channel_group_order(self):
        self.assertEqual(
            list(check.GROUP_ORDER),
            ["📺央视频道", "📡卫视频道", "🌏港澳台频道", "🏀体育频道", "⚽足球频道"]
        )

    def test_new_hk_channels_are_classified(self):
        for name in ("星空卫视", "阳光卫视", "ViuTV", "HBO中文"):
            with self.subTest(name=name):
                self.assertIn('group-title="🌏港澳台频道"', check.classify(
                    f'#EXTINF:-1 group-title="港台",{name}'
                ))

    def test_excluded_channel_is_filtered(self):
        self.assertIsNone(check.classify(
            '#EXTINF:-1 group-title="港台",日本NHK'
        ))


if __name__ == "__main__":
    unittest.main()
