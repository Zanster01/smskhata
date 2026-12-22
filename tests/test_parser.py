import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from smskhata import parse_sms, parse_many, monthly_summary

SAMPLE = os.path.join(os.path.dirname(__file__), "..",
                      "examples", "sample_sms.txt")


class TestParseSms(unittest.TestCase):
    def test_hdfc_debit_upi(self):
        t = parse_sms("Rs.349.00 debited from A/c XX4821 on 02-12-2026 "
                      "to VPA swiggy@icici. Avl Bal Rs.18,240.55. "
                      "Ref No 633812345678")
        self.assertIsNotNone(t)
        self.assertEqual(t.amount, 349.00)
        self.assertEqual(t.type, "debit")
        self.assertEqual(t.date, "2026-12-02")
        self.assertEqual(t.upi_id, "swiggy@icici")
        self.assertEqual(t.balance, 18240.55)
        self.assertEqual(t.category, "food")
        self.assertEqual(t.reference, "633812345678")

    def test_salary_credit(self):
        t = parse_sms("INR 25,000.00 credited to your A/c XX4821 on "
                      "01-Dec-26 by SALARY ACME PVT LTD. "
                      "Available Balance INR 42,105.00")
        self.assertEqual(t.type, "credit")
        self.assertEqual(t.amount, 25000.00)
        self.assertEqual(t.date, "2026-12-01")
        self.assertEqual(t.category, "salary")
        self.assertEqual(t.balance, 42105.00)

    def test_gpay_paid_recharge(self):
        t = parse_sms("You paid Rs.199 to Jio Recharge via UPI on "
                      "03/12/2026. UPI Ref: 633900112233")
        self.assertEqual(t.type, "debit")
        self.assertEqual(t.amount, 199)
        self.assertEqual(t.category, "recharge")

    def test_card_spent_shopping(self):
        t = parse_sms("Rs 540.50 spent at AMAZON on 05-Dec-2026 using "
                      "HDFC Bank Card XX9912. Avl Bal Rs.17,700.05")
        self.assertEqual(t.type, "debit")
        self.assertEqual(t.amount, 540.50)   # not the balance
        self.assertEqual(t.balance, 17700.05)
        self.assertEqual(t.category, "shopping")

    def test_received_from_person(self):
        t = parse_sms("UPI: Rs.1,200 received from RAMESH KUMAR "
                      "(ramesh.k@okhdfcbank) on Dec 6, 2026. "
                      "Ref 633955667788")
        self.assertEqual(t.type, "credit")
        self.assertEqual(t.date, "2026-12-06")
        self.assertEqual(t.upi_id, "ramesh.k@okhdfcbank")

    def test_otp_and_promo_skipped(self):
        self.assertIsNone(parse_sms(
            "Your OTP is 482913. Do not share it with anyone."))
        self.assertIsNone(parse_sms(
            "You won a pre-approved loan offer of Rs.5,00,000. "
            "Apply now!"))
        self.assertIsNone(parse_sms("Hello, your statement is ready."))

    def test_refund_is_credit(self):
        t = parse_sms("Refund of Rs.499 credited to A/c XX4821 on "
                      "11-Dec-2026 from FLIPKART. Avl Bal Rs.16,050.05")
        self.assertEqual(t.type, "credit")
        self.assertEqual(t.amount, 499)


class TestParseMany(unittest.TestCase):
    def test_sample_file_dedupe_and_skip(self):
        with open(SAMPLE, encoding="utf-8") as f:
            rows = parse_many(f.read())
        # 11 messages: 1 OTP + 1 promo skipped, 1 exact duplicate removed
        self.assertEqual(len(rows), 8)
        dates = [r.date for r in rows]
        self.assertEqual(dates, sorted(dates))

    def test_monthly_summary(self):
        with open(SAMPLE, encoding="utf-8") as f:
            rows = parse_many(f.read())
        s = monthly_summary(rows)["2026-12"]
        self.assertEqual(s["income"], 25000 + 1200 + 499)
        self.assertEqual(s["expense"],
                         349 + 199 + 540.50 + 850 + 2499)
        self.assertEqual(s["net"], round(s["income"] - s["expense"], 2))
        self.assertIn("food", s["by_category"])


if __name__ == "__main__":
    unittest.main()
