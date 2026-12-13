import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.pop("FIREWORKS_API_KEY", None)
import app

class TestDemoPipeline(unittest.TestCase):
    def test_free_contest_eligible(self):
        r = app.run_pipeline("Grand prize $50,000. Deadline December 20, 2026. Open to ages 18+. No purchase necessary.")
        self.assertEqual(r["judged"]["verdict"], "LAYAK DICOBA")
        self.assertIn(50000.0, r["facts"]["prizes_usd"])
        self.assertEqual(len(r["stages"]), 3)

    def test_fee_gate_skips(self):
        r = app.run_pipeline("Prize $1,000. An entry fee and refundable bond are required. KYC identity verification for winners.")
        self.assertEqual(r["judged"]["verdict"], "SKIP")
        self.assertTrue(r["facts"]["kyc_gate"])

if __name__ == "__main__":
    unittest.main()
