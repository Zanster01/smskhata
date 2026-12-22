# 📒 SMSKhata

**Bank SMS paste karo, saaf khata pao — data phone se bahar nahi jata.**

SMSKhata turns messy Indian bank / UPI SMS alerts into a clean
expense-and-income ledger (CSV, ready for Excel / Google Sheets).
Paste a month of SMS, get a sorted khata with categories and a monthly
summary — **100% offline**. No account, no server, no tracking.
Your financial SMS never leave your device.

> Expense apps ask for your SMS permission and upload your bank alerts
> to their cloud. SMSKhata does the opposite: the parsing happens
> locally, in plain Python / plain JavaScript you can read.

## Why

- Every Indian bank already sends you a perfect transaction log — your SMS inbox.
- Nobody wants to type 200 transactions into a spreadsheet by hand.
- Giving a random app read access to *all* your SMS (OTPs included) is a privacy risk.
- So: paste only the alerts you choose, parse them offline, keep the CSV.

## Features

- 🏦 Parses common Indian formats: HDFC / SBI / ICICI style alerts,
  UPI / GPay / PhonePe style messages, card-spend alerts, refunds, salary credits
- 💸 Extracts amount, debit/credit, date, merchant, UPI id, masked account,
  available balance and reference/UTR number
- 🏷️ Auto-category guess: food, travel, recharge/bills, shopping,
  entertainment, health, salary, transfer
- 🚫 Skips OTPs, loan offers and promo SMS automatically
- ♻️ Removes duplicate alerts (same SMS forwarded twice = one row)
- 📅 Monthly summary: income, expense, net, spend by category
- 📄 CSV output for Excel / Google Sheets, or `--json`
- 🌐 `demo.html` — single-file browser version, works offline, no install
- 🐍 Pure Python standard library. Zero dependencies.

## Demo

Input (`examples/sample_sms.txt`, fictional data — 11 messages,
including an OTP, a loan promo and a duplicate):

```text
Rs.349.00 debited from A/c XX4821 on 02-12-2026 to VPA swiggy@icici.
Avl Bal Rs.18,240.55. Ref No 633812345678

INR 25,000.00 credited to your A/c XX4821 on 01-Dec-26 by
SALARY ACME PVT LTD. Available Balance INR 42,105.00
...
```

Output:

| date | amount | type | merchant | category | balance |
|---|---|---|---|---|---|
| 2026-12-01 | 25000.0 | credit | SALARY ACME PVT LTD | salary | 42105.0 |
| 2026-12-02 | 349.0 | debit | swiggy | food | 18240.55 |
| 2026-12-03 | 199.0 | debit | Jio Recharge | recharge | |
| 2026-12-05 | 540.5 | debit | AMAZON | shopping | 17700.05 |
| 2026-12-06 | 1200.0 | credit | RAMESH KUMAR | transfer | |
| 2026-12-07 | 850.0 | debit | UBER INDIA | travel | 18050.05 |
| 2026-12-10 | 2499.0 | debit | blinkit | shopping | 15551.05 |
| 2026-12-11 | 499.0 | credit | FLIPKART | shopping | 16050.05 |

```text
Monthly summary
2026-12: income Rs26,699.00 | expense Rs4,437.50 | net Rs22,261.50 | 8 txns
    shopping        Rs3,039.50
    travel          Rs850.00
    food            Rs349.00
    recharge        Rs199.00
```

OTP, promo and the duplicate were dropped automatically.

## Usage

```bash
git clone https://github.com/Zanster01/smskhata.git
cd smskhata

# txt file -> CSV on screen, with monthly summary
python3 -m smskhata examples/sample_sms.txt --summary

# your SMS -> ledger.csv
python3 -m smskhata my_sms.txt -o ledger.csv --summary

# or pipe it
cat my_sms.txt | python3 -m smskhata - --json
```

Separate messages with a blank line (or `---`, or one SMS per line).

No Python? Open `demo.html` in any browser, paste SMS, download the CSV.
It runs fully offline — turn off your internet and it still works.

As a library:

```python
from smskhata import parse_many, monthly_summary

rows = parse_many(open("my_sms.txt").read())
print(monthly_summary(rows))
```

## Tests

```bash
python3 -m unittest discover -s tests -v
# Ran 9 tests ... OK
```

## How it works

Regex-based extraction with bank-wording priority (`debited`/`credited`
beat generic verbs), balance-aware amount picking (the transaction amount
is never confused with the available balance), multi-format date parsing
(`02-12-2026`, `01-Dec-26`, `Dec 6, 2026`), keyword category guessing and
hash-based de-duplication. No ML, no network calls — every rule is readable
in `smskhata/parser.py`.

## Roadmap

- [ ] More bank formats (Axis, Kotak, PNB, BOB, Paytm Payments Bank)
- [ ] Hindi SMS alerts
- [ ] Excel `.xlsx` export with formatted summary sheet
- [ ] Budget alerts ("food pe iss mahine Rs2,000 cross ho gaya")
- [ ] Split-expense tagging for roommates / trips
- [ ] Android share-target: share SMS straight into the demo page

## Privacy

SMSKhata makes **zero network requests**. There is nothing to sign up for
and nowhere for your data to go. All sample data in this repo is fictional.

## Author

Built by [Tushar Parihar](https://github.com/Zanster01) (Zanster Labs) —
Python automation & data operations, Kanpur 🇮🇳.
Sister tool: SheetSaaf, an offline Excel/CSV cleaner.

MIT License.
