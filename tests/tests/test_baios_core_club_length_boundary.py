"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""
import unittest

from domains.customer_club.membership import normalize_mobile


CASES = (
    ('0900000000', None),
    ('090000000000', None),
    ('+9890000000', None),
    ('+9890000000000', None),
    ('+98900', None),
    ('+9890000', None),
    ('+98900000', None),
    ('+989000000', None),
    ('+98900000000', None),
    ('+98900000000000', None),
    ('+989000000000000', None),
    ('+98900123456', None),
    ('+9890012345678', None),
    ('0900', None),
    ('0900000', None),
    ('090000000', None),
    ('09000000000000', None),
    ('0900123456', None),
    ('090012345678', None),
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
