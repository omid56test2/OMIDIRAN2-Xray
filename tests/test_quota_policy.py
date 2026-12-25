import unittest

from quota_policy import quota_allowance


class QuotaAllowanceTests(unittest.TestCase):
    def test_unlimited_quota_accepts_the_whole_chunk(self):
        self.assertEqual(quota_allowance({"limit_bytes": 0, "used_bytes": 999}, 4096), 4096)

    def test_chunk_fitting_remaining_quota_is_accepted(self):
        self.assertEqual(quota_allowance({"limit_bytes": 100, "used_bytes": 70}, 20), 20)

    def test_chunk_crossing_quota_is_trimmed_to_remaining_bytes(self):
        self.assertEqual(quota_allowance({"limit_bytes": 100, "used_bytes": 90}, 25), 10)

    def test_exhausted_quota_accepts_no_more_bytes(self):
        self.assertEqual(quota_allowance({"limit_bytes": 100, "used_bytes": 100}, 1), 0)

    def test_invalid_counters_and_empty_chunks_fail_closed(self):
        self.assertEqual(quota_allowance({"limit_bytes": "bad", "used_bytes": 0}, 1), 0)
        self.assertEqual(quota_allowance({"limit_bytes": 100, "used_bytes": 0}, 0), 0)
        self.assertEqual(quota_allowance({"limit_bytes": 100, "used_bytes": 0}, -1), 0)
        self.assertEqual(quota_allowance(None, 1), 0)


if __name__ == "__main__":
    unittest.main()
