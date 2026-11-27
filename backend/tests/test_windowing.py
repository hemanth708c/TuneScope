import unittest

from backend.app.windowing import build_windows, summarize_votes


WINDOW = 661_794
HOP = 330_750
MINIMUM = 660_000


class WindowingTests(unittest.TestCase):
    def test_short_but_training_length_audio_is_one_unpadded_window(self):
        windows = build_windows(
            660_000, window_samples=WINDOW, hop_samples=HOP,
            minimum_samples=MINIMUM, max_windows=128,
        )
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0].sample_count, 660_000)
        self.assertEqual(windows[0].end_sample, 660_000)

    def test_audio_below_training_minimum_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "too short"):
            build_windows(
                659_999, window_samples=WINDOW, hop_samples=HOP,
                minimum_samples=MINIMUM, max_windows=128,
            )

    def test_full_windows_have_fifteen_second_hop_and_end_aligned_tail(self):
        total = WINDOW + HOP + 100
        windows = build_windows(
            total, window_samples=WINDOW, hop_samples=HOP,
            minimum_samples=MINIMUM, max_windows=128,
        )
        self.assertEqual([w.start_sample for w in windows], [0, HOP, 330_850])
        self.assertEqual(windows[-1].end_sample, total)
        self.assertTrue(windows[-1].end_aligned)
        self.assertEqual(windows[-1].sample_count, WINDOW)
        self.assertGreater(windows[-1].overlap_with_previous_samples, 0)

    def test_no_duplicate_end_window_when_regular_window_reaches_end(self):
        windows = build_windows(
            WINDOW + HOP, window_samples=WINDOW, hop_samples=HOP,
            minimum_samples=MINIMUM, max_windows=128,
        )
        self.assertEqual(len(windows), 2)
        self.assertTrue(windows[-1].end_aligned)

    def test_incomplete_tail_is_not_padded(self):
        windows = build_windows(
            WINDOW + 100, window_samples=WINDOW, hop_samples=HOP,
            minimum_samples=MINIMUM, max_windows=128,
        )
        self.assertEqual(len(windows), 2)
        self.assertTrue(all(window.sample_count == WINDOW for window in windows))
        self.assertTrue(windows[-1].end_aligned)

    def test_window_limit_is_enforced(self):
        with self.assertRaises(OverflowError):
            build_windows(
                WINDOW * 5, window_samples=WINDOW, hop_samples=HOP,
                minimum_samples=MINIMUM, max_windows=2,
            )


class VoteTests(unittest.TestCase):
    MODELS = ["knn", "svm", "decision_tree", "logistic_regression"]
    GENRES = ["Rock", "Jazz", "Pop"]

    def test_consensus_requires_strictly_more_than_half(self):
        rows = [
            {"knn": "Rock", "svm": "Rock", "decision_tree": "Jazz", "logistic_regression": "Jazz"},
        ]
        result = summarize_votes(rows, self.MODELS, self.GENRES)
        self.assertIsNone(result["final_genre"])
        self.assertFalse(result["consensus"])
        self.assertIsNone(result["agreement_score"])
        self.assertEqual(result["leading_vote_share"], 50.0)

    def test_strict_majority_has_transparent_share_and_model_stability(self):
        rows = [
            {"knn": "Rock", "svm": "Rock", "decision_tree": "Rock", "logistic_regression": "Jazz"},
            {"knn": "Rock", "svm": "Jazz", "decision_tree": "Rock", "logistic_regression": "Jazz"},
        ]
        result = summarize_votes(rows, self.MODELS, self.GENRES)
        self.assertEqual(result["final_genre"], "Rock")
        self.assertEqual(result["agreement_score"], 62.5)
        self.assertEqual(result["model_stability"]["knn"]["most_frequent_genre"], "Rock")
        self.assertTrue(result["model_stability"]["knn"]["mode_tied"] is False)

    def test_model_stability_tie_has_no_forced_mode(self):
        rows = [
            {"knn": "Rock", "svm": "Rock", "decision_tree": "Jazz", "logistic_regression": "Jazz"},
            {"knn": "Jazz", "svm": "Jazz", "decision_tree": "Rock", "logistic_regression": "Rock"},
        ]
        result = summarize_votes(rows, self.MODELS, self.GENRES)
        self.assertIsNone(result["model_stability"]["knn"]["most_frequent_genre"])
        self.assertTrue(result["model_stability"]["knn"]["mode_tied"])


if __name__ == "__main__":
    unittest.main()
