"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""
import unittest

from domains.customer_club.membership import normalize_mobile


CASES = (
    ('09\u200e000000001', None),
    ('\u061c+989000000002', None),
    ('09000000003\u2069', None),
    ('+9890000000\u061c02', None),
    ('+9890000000\u200e02', None),
    ('+9890000000\u200f04', None),
    ('+98900\u061c00000\u200f07', None),
    ('+\u200e989000000006', None),
    ('090000000\u061c01', None),
    ('090000000\u200e01', None),
    ('090000000\u200e02', None),
    ('090000000\u200f03', None),
    ('090000000\u206605\u2069', None),
    ('0900\u200e0000002', None),
    ('\u061c09000000001', None),
    ('\u202a09000000004\u202c', None),
    ('\u202e+989000000008\u202c', None),
    ('\u202e09000000003\u202c', None),
    ('\u2066+989000000003\u2069', None),
    ('\u2066+989000000005\u2069', None),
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
