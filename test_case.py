import unittest
import pandas as pd
from fastapi.testclient import TestClient
from api import app
from decision import decide, DATA


class TestCase(unittest.TestCase):
    def test_history(self):
        h = pd.read_csv(DATA / "history.csv")
        self.assertEqual(len(h), 8772)
        self.assertEqual(len(set(h.origin) | set(h.destination)), 10)
        self.assertEqual(h.ship.nunique(), 15)
        self.assertTrue((h.cancelled <= h.requests).all())
        self.assertFalse(h.duplicated(["departure", "od", "lead"]).any())

    def test_reversal(self):
        r = decide()
        self.assertEqual(r["action"], "ACCEPT")
        self.assertEqual(decide(demand=1.25)["action"], "DECLINE")
        self.assertAlmostEqual(
            r["gain_vs_decline"], 75900 - r["opportunity_cost"], places=2
        )

    def test_bound(self):
        with self.assertRaises(ValueError):
            decide(size=96)

    def test_api(self):
        c = TestClient(app)
        self.assertEqual(c.get("/decision?size=0").status_code, 422)
        self.assertEqual(c.get("/decision?price=2000").json()["action"], "DECLINE")
        self.assertEqual(c.get("/").status_code, 200)


if __name__ == "__main__":
    unittest.main()
