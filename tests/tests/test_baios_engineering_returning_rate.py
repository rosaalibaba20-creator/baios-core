import unittest
from domains.customer_club.returning_rate import returning_rate_bps
class ReturningRateTests(unittest.TestCase):
    def test_valid(self):
        for a,b,expected in [(0,0,None),(5,0,None),(0,5,-10000),(5,5,0),(8,5,6000),(2,3,-3334),(4,3,3333)]:
            self.assertEqual(returning_rate_bps(a,b),expected)
    def test_invalid(self):
        for a,b in [(-1,0),(0,-1),(True,0),(0,False),(1.2,0),(0,'3'),(None,0)]:
            with self.assertRaises(ValueError):
                returning_rate_bps(a,b)
