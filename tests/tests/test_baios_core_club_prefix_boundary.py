"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""
import unittest

from domains.customer_club.membership import normalize_mobile


CASES = (
    ('98900000001', None),
    ('+980900000001', None),
    ('00989000000001', None),
    ('08000000001', None),
    ('+979000000', None),
    ('+97900000000', None),
    ('+980900000000', None),
    ('+988000000', None),
    ('+98800000000', None),
    ('009890000000', None),
    ('080000000', None),
    ('0800000000', None),
    ('989000000', None),
    ('98900000000', None),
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
