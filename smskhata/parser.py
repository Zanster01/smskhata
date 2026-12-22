"""SMSKhata parser: Indian bank / UPI SMS text -> clean ledger rows.

100% offline. No network, no telemetry, standard library only.
All sample data in this repo is fictional.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, asdict
from datetime import date
from typing import Iterable, Optional

# ---------------------------------------------------------------- patterns
AMOUNT_RE = re.compile(
    r"(?:Rs\.?|INR|₹)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.IGNORECASE
)
BALANCE_RE = re.compile(
    r"(?:avl\.?\s*bal(?:ance)?|available\s+balance|bal(?:ance)?|a/c\s+bal)"
    r"[^0-9₹]{0,12}(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
    re.IGNORECASE,
)
UPI_ID_RE = re.compile(r"\b([a-zA-Z0-9._\-]{2,}@[a-zA-Z]{2,})\b")
ACCOUNT_RE = re.compile(
    r"(?:a/c|acct?|account)\s*(?:no\.?)?\s*[:\-]?\s*([xX\*]{1,}[0-9]{3,4}|[0-9]{3,4}\b)",
    re.IGNORECASE,
)
REF_RE = re.compile(
    r"(?:ref(?:erence)?\s*(?:no\.?)?|utr|txn\s*(?:id|no\.?)?|rrn)\s*[:\-]?\s*([A-Za-z0-9]{6,})",
    re.IGNORECASE,
)

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"])}

DATE_PATTERNS = [
    # 22-12-2026 / 22/12/26 / 22.12.2026
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b"), "dmy"),
    # 22-Dec-26 / 22 Dec 2026 / 22-Dec-2026
    (re.compile(r"\b(\d{1,2})[-\s](Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[-\s,]+(\d{2,4})\b",
                re.IGNORECASE), "dmony"),
    # Dec 22, 2026
    (re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2}),?\s+(\d{4})\b",
                re.IGNORECASE), "mondy"),
]

DEBIT_WORDS = [
    "debited", "debit", "paid", "sent", "spent", "withdrawn", "withdrawal",
    "purchase", "charged", "deducted", "transferred to", "payment of",
    "you paid", "txn of rs", "dr ",
]
CREDIT_WORDS = [
    "credited", "credit", "received", "deposited", "refund", "cashback",
    "added to", "cr ", "salary",
]
SKIP_WORDS = [
    "otp", "one time password", "do not share", "offer", "win ", "won ",
    "pre-approved", "preapproved", "apply now", "loan offer", "kyc",
    "will be debited", "is due", "due date", "minimum amount due",
    "statement is ready", "e-statement",
]

CATEGORY_KEYWORDS = [
    ("food", ["swiggy", "zomato", "dominos", "pizza", "restaurant", "cafe",
              "dhaba", "food", "burger", "biryani", "chai"]),
    ("travel", ["uber", "ola", "rapido", "irctc", "railway", "petrol",
                "fuel", "hpcl", "iocl", "bpcl", "metro", "redbus", "flight",
                "indigo", "makemytrip", "fastag"]),
    ("recharge", ["recharge", "jio", "airtel", "vi ", "vodafone", "bsnl",
                  "dth", "broadband", "electricity", "uppcl", "billdesk",
                  "bill payment", "gas bill", "water bill"]),
    ("shopping", ["amazon", "flipkart", "myntra", "meesho", "ajio",
                  "bigbasket", "blinkit", "zepto", "dmart", "shopping",
                  "store", "mart"]),
    ("entertainment", ["netflix", "hotstar", "spotify", "prime video",
                       "bookmyshow", "pvr", "inox", "youtube"]),
    ("health", ["pharmacy", "apollo", "hospital", "clinic", "medical",
                "1mg", "pharmeasy"]),
    ("salary", ["salary", "payroll", "stipend"]),
    ("transfer", ["upi", "imps", "neft", "rtgs", "transfer", "vpa"]),
]


@dataclass
class Transaction:
    date: Optional[str]          # ISO yyyy-mm-dd or None
    amount: float
    type: str                    # "debit" | "credit"
    merchant: str
    upi_id: str
    account: str
    balance: Optional[float]
    category: str
    reference: str
    raw: str

    def to_dict(self) -> dict:
        return asdict(self)


def _money(s: str) -> float:
    return float(s.replace(",", ""))


def _parse_date(text: str) -> Optional[str]:
    for pattern, kind in DATE_PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        try:
            if kind == "dmy":
                d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            elif kind == "dmony":
                d = int(m.group(1)); mo = MONTHS[m.group(2).lower()[:3]]
                y = int(m.group(3))
            else:
                mo = MONTHS[m.group(1).lower()[:3]]
                d, y = int(m.group(2)), int(m.group(3))
            if y < 100:
                y += 2000
            return date(y, mo, d).isoformat()
        except (ValueError, KeyError):
            continue
    return None


def _txn_type(low: str) -> Optional[str]:
    # Explicit bank wording wins over generic words.
    if "debited" in low or "withdrawn" in low:
        return "debit"
    if "credited" in low or "deposited" in low or "refund" in low:
        return "credit"
    debit = any(w in low for w in DEBIT_WORDS)
    credit = any(w in low for w in CREDIT_WORDS)
    if debit and not credit:
        return "debit"
    if credit and not debit:
        return "credit"
    if debit and credit:
        # "Rs X paid to ... received by" style: first verb decides.
        first_debit = min((low.find(w) for w in DEBIT_WORDS if w in low),
                          default=10 ** 9)
        first_credit = min((low.find(w) for w in CREDIT_WORDS if w in low),
                           default=10 ** 9)
        return "debit" if first_debit < first_credit else "credit"
    return None


def _merchant(text: str, upi_id: str) -> str:
    patterns = [
        r"(?:paid|sent|transferred)\s+to\s+([A-Za-z0-9 .&'\-]{2,40}?)(?:\s+via|\s+on|\s+ref|\.|,|$)",
        r"(?:received\s+from|credited\s+by|from)\s+([A-Za-z0-9 .&'\-]{2,40}?)(?:\s*\(|\s+via|\s+on|\s+ref|\.|,|$)",
        r"\bby\s+([A-Z][A-Za-z0-9 .&'\-]{2,40}?)(?:\s*\(|\s+via|\s+on|\.|,|$)",
        r"(?:at|to)\s+([A-Z][A-Za-z0-9 .&'\-]{2,40}?)(?:\s+on|\s+via|\.|,|$)",
        r"Info[:\-]?\s*(?:UPI/[^/]+/)?([A-Za-z0-9 .&'\-]{2,40}?)(?:/|\.|,|$)",
        r"(?:merchant|payee)[:\-]?\s*([A-Za-z0-9 .&'\-]{2,40}?)(?:\.|,|$)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            name = re.sub(r"\s+", " ", m.group(1)).strip(" .-")
            name = re.sub(r"^(vpa|upi)\s+", "", name, flags=re.IGNORECASE)
            if name and not AMOUNT_RE.search(name) and len(name) > 1:
                # Drop trailing date-ish fragments
                name = re.split(r"\s+\d{1,2}[-/ ]", name)[0].strip()
                if name:
                    return name
    if upi_id:
        return upi_id.split("@")[0]
    return ""


def _category(text_low: str, merchant: str, txn_type: str) -> str:
    hay = f"{merchant.lower()} {text_low}"
    for category, keywords in CATEGORY_KEYWORDS:
        if any(k in hay for k in keywords):
            if category == "salary" and txn_type != "credit":
                continue
            return category
    return "income" if txn_type == "credit" else "other"


def parse_sms(text: str) -> Optional[Transaction]:
    """Parse one SMS. Returns None for OTP/promo/non-transaction messages."""
    raw = re.sub(r"\s+", " ", text).strip()
    if not raw:
        return None
    low = raw.lower()
    if any(w in low for w in SKIP_WORDS):
        # A real debit/credit alert that also mentions a due date is rare;
        # OTP/promo safety wins.
        if "debited" not in low and "credited" not in low:
            return None
        if "otp" in low or "do not share" in low:
            return None

    txn_type = _txn_type(low)
    if txn_type is None:
        return None

    balance = None
    bal_match = BALANCE_RE.search(raw)
    if bal_match:
        balance = _money(bal_match.group(1))

    # Transaction amount = first money figure that is not the balance.
    amount = None
    for m in AMOUNT_RE.finditer(raw):
        value = _money(m.group(1))
        if balance is not None and value == balance and bal_match \
                and m.start() >= bal_match.start():
            continue
        amount = value
        break
    if amount is None:
        return None

    upi_match = UPI_ID_RE.search(raw)
    upi_id = upi_match.group(1) if upi_match else ""
    # Emails are not UPI ids.
    if upi_id.lower().endswith((".com", ".in", ".co", ".net", ".org")):
        upi_id = ""

    acct_match = ACCOUNT_RE.search(raw)
    ref_match = REF_RE.search(raw)
    merchant = _merchant(raw, upi_id)

    return Transaction(
        date=_parse_date(raw),
        amount=amount,
        type=txn_type,
        merchant=merchant,
        upi_id=upi_id,
        account=acct_match.group(1) if acct_match else "",
        balance=balance,
        category=_category(low, merchant, txn_type),
        reference=ref_match.group(1) if ref_match else "",
        raw=raw,
    )


def split_messages(text: str) -> list[str]:
    """Split pasted text into messages.

    Supports blank-line separation, '---' separators, and one-SMS-per-line.
    """
    text = text.strip()
    if not text:
        return []
    if "\n---" in text or text.startswith("---"):
        parts = re.split(r"\n?-{3,}\n?", text)
    elif "\n\n" in text:
        parts = re.split(r"\n\s*\n", text)
    else:
        parts = text.splitlines()
    return [p.strip() for p in parts if p.strip()]


def parse_many(text: str, dedupe: bool = True) -> list[Transaction]:
    rows: list[Transaction] = []
    seen: set[str] = set()
    for message in split_messages(text):
        txn = parse_sms(message)
        if txn is None:
            continue
        if dedupe:
            key_src = "|".join([
                txn.date or "", f"{txn.amount:.2f}", txn.type,
                txn.merchant.lower(), txn.reference,
                "" if txn.balance is None else f"{txn.balance:.2f}",
            ])
            key = hashlib.sha1(key_src.encode()).hexdigest()
            if key in seen:
                continue
            seen.add(key)
        rows.append(txn)
    rows.sort(key=lambda t: (t.date or "9999-12-31"))
    return rows


def monthly_summary(rows: Iterable[Transaction]) -> dict:
    """{yyyy-mm: {income, expense, net, count, by_category}}"""
    summary: dict = {}
    for t in rows:
        month = (t.date or "unknown")[:7]
        bucket = summary.setdefault(month, {
            "income": 0.0, "expense": 0.0, "net": 0.0,
            "count": 0, "by_category": {},
        })
        bucket["count"] += 1
        if t.type == "credit":
            bucket["income"] += t.amount
        else:
            bucket["expense"] += t.amount
            cat = bucket["by_category"]
            cat[t.category] = cat.get(t.category, 0.0) + t.amount
        bucket["net"] = bucket["income"] - bucket["expense"]
    for bucket in summary.values():
        for key in ("income", "expense", "net"):
            bucket[key] = round(bucket[key], 2)
        bucket["by_category"] = {
            k: round(v, 2)
            for k, v in sorted(bucket["by_category"].items(),
                               key=lambda kv: -kv[1])
        }
    return dict(sorted(summary.items()))
