import unittest
from domains.customer_club.report_summary import summarize_counts

class ReportSummaryTests(unittest.TestCase):
    def test_counts(self):
        for a, b in [(0, 0), (7, 3), (100, 1)]:
            self.assertEqual(summarize_counts(a, b), {"new_members": a, "returning_members": b})

    def test_invalid(self):
        for a, b in [(-1, 0), (0, -1), (True, 0), (0, False), (1.5, 0), (0, "2"), (None, 0)]:
            with self.assertRaises(ValueError):
                summarize_counts(a, b)
