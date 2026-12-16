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
        self.assertIn('group-title="🏅体育频道"', check.classify(
            '#EXTINF:-1 group-title="体育",CCTV5'
        ))

    def test_basketball_has_own_group(self):
        self.assertIn('group-title="🏀篮球直播"', check.classify(
            '#EXTINF:-1 group-title="体育",NBA赛事'
        ))

    def test_only_requested_henan_local_channels_are_kept(self):
        self.assertIn('group-title="🏙️地方频道"', check.classify(
            '#EXTINF:-1 group-title="地方",河南梨园频道'
        ))
        self.assertIsNone(check.classify(
            '#EXTINF:-1 group-title="地方",郑州新闻频道'
        ))

    def test_hong_kong_31_is_kept(self):
        self.assertIn('group-title="🌏港澳台频道"', check.classify(
            '#EXTINF:-1 group-title="港台",香港31台'
        ))

    def test_hong_kong_taiwan_group(self):
        self.assertIn('group-title="🌏港澳台频道"', check.classify(
            '#EXTINF:-1 group-title="港台",翡翠台'
        ))

    def test_local_station_is_classified(self):
        self.assertIn('group-title="🏙️地方频道"', check.classify(
            '#EXTINF:-1 group-title="地方",河南都市频道'
        ))

    def test_excluded_channel_is_filtered(self):
        self.assertIsNone(check.classify(
            '#EXTINF:-1 group-title="港台",日本NHK'
        ))


if __name__ == "__main__":
    unittest.main()
