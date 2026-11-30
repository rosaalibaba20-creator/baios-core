"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""
import unittest

from domains.customer_club.membership import normalize_mobile


CASES = (
    ('0900-0000001', None),
    ('+98900-0000001', None),
    ('09+000000001', None),
    ('++989000000001', None),
    ('+98-90012345678', None),
    ('+98900-+00-02', None),
    ('+98900--000-03', None),
    ('+98900-000+0000', None),
    ('+98900-000-+0000', None),
    ('+98900-000-000', None),
    ('+98900-000-01', None),
    ('+98900-0000-0000', None),
    ('+98900-123-4567', None),
    ('0900+12345678', None),
    ('0900-+00-02', None),
    ('0900-+000-0000', None),
    ('0900--000-03', None),
    ('0900-000-000', None),
    ('0900-000-01', None),
    ('0900-0000-0000', None),
    ('0900-123-4567', None),
    ('0900123-45678', None),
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
