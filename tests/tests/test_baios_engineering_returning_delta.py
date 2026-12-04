import unittest
from domains.customer_club.returning_delta import returning_delta
class ReturningDeltaTests(unittest.TestCase):
    def test_valid(self):
        for a,b in [(0,0),(0,7),(9,2),(5,5),(10**30,1)]:
            self.assertEqual(returning_delta(a,b),a-b)
    def test_invalid(self):
        for a,b in [(-1,0),(0,-1),(True,0),(0,False),(1.2,0),(0,'3'),(None,0),(0,None)]:
            with self.assertRaises(ValueError):
                returning_delta(a,b)
