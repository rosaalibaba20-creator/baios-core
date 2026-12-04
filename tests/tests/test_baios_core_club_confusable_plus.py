"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""
import unittest

from domains.customer_club.membership import normalize_mobile


CASES = (
    ('＋989000000001', None),
    ('﹢989000000002', None),
    ('＋989000000003', None),
    ('﹢989000000003', None),
    ('﹢989000000004', None),
    ('﹢989000000006', None),
    ('＋989000000002', None),
    ('＋989000000005', None),
)


class TestMobileNormalizationBoundary(unittest.TestCase):
    def test_mobile_contract(self):
        for raw, result in CASES:
            with self.subTest(raw=raw):
                if result is None:
                    with self.assertRaises(ValueError):
                        normalize_mobile(raw)
                else:
                    self.assertEqual(normalize_mobile(raw), result)
