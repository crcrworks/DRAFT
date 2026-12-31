import unittest

from prototype.viterbi_ime import (
    LearningTracker,
    UserDictionary,
    ViterbiConverter,
    load_dictionary,
    run_repro,
)


class ViterbiPrototypeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.user_dict = UserDictionary()
        self.converter = ViterbiConverter(load_dictionary(), user_dict=self.user_dict)

    def test_particle_start_cost_adjustment(self) -> None:
        self.assertEqual(
            self.converter.convert("はてんき", particle_start_friendly=True),
            "は天気",
        )
        # Without particle-start tuning, BOS -> particle is penalized heavily.
        self.assertNotEqual(
            self.converter.convert("はてんき", particle_start_friendly=False),
            "は天気",
        )

    def test_kansai_conversion(self) -> None:
        self.assertEqual(self.converter.convert("ほんまやねん"), "ほんまやねん")
        self.assertEqual(self.converter.convert("あかんやわ"), "あかんやわ")

    def test_no_one_shot_learning(self) -> None:
        tracker = LearningTracker(self.user_dict, promote_threshold=3)
        self.assertFalse(tracker.record_commit("さいこう", "再校"))
        self.assertFalse(tracker.record_commit("さいこう", "再校"))
        self.assertEqual(self.user_dict.list_entries(), [])

        self.assertTrue(tracker.record_commit("さいこう", "再校"))
        self.assertEqual(self.converter.convert("さいこう"), "再校")

    def test_screen_share_mode_blocks_learning_and_hides_user_dict(self) -> None:
        tracker = LearningTracker(self.user_dict, promote_threshold=2)
        self.assertFalse(tracker.record_commit("ひみつ", "秘密", screen_share_mode=True))
        self.assertFalse(tracker.record_commit("ひみつ", "秘密", screen_share_mode=True))
        self.assertEqual(tracker.count_of("ひみつ", "秘密"), 0)

        self.user_dict.add("さいこう", "再校")
        self.assertEqual(self.converter.convert("さいこう", screen_share_mode=False), "再校")
        self.assertEqual(self.converter.convert("さいこう", screen_share_mode=True), "最高")

    def test_user_dict_list_delete_and_export_tsv(self) -> None:
        self.user_dict.add("どらふと", "DRAFT")
        self.user_dict.add("さいこう", "再校")
        tsv = self.user_dict.export_tsv()
        self.assertIn("どらふと\tDRAFT\tnoun\t2000", tsv)
        self.assertIn("さいこう\t再校\tnoun\t2000", tsv)

        self.assertTrue(self.user_dict.delete("どらふと", "DRAFT"))
        self.assertFalse(self.user_dict.delete("どらふと", "DRAFT"))
        self.assertEqual([e.surface for e in self.user_dict.list_entries()], ["再校"])

    def test_repro_cases_pass(self) -> None:
        self.assertEqual(run_repro(), 0)


if __name__ == "__main__":
    unittest.main()
