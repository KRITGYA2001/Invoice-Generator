#!/usr/bin/env python3
"""India GST invoice calculator (step 1 of 2).

Reads one invoice as JSON (a file path, or - for stdin), checks GSTINs and
the fields a GST invoice needs, decides CGST+SGST/UTGST or IGST from the
place of supply, and works out every line, freight tax, the HSN-wise tax
summary, round-off and the amount in words. Prints the result as JSON,
which render_invoice.py turns into a print-ready invoice.

Standard library only. No network access. The state code table is
embedded below.

Usage:
  python3 gst_calc.py invoice.json > calc.json
  python3 gst_calc.py invoice.json --counter-file invoice_counter.json > calc.json
  cat invoice.json | python3 gst_calc.py - --validate-only

Exit code 0 = ok, 2 = input errors (the JSON then has ok=false and error).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import OrderedDict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

TWO = Decimal("0.01")
ZERO = Decimal("0")

# GST state / UT codes. Codes in UT_CODES use UTGST instead of SGST.
STATES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab",
    "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana", "07": "Delhi",
    "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
    "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur",
    "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam",
    "19": "West Bengal", "20": "Jharkhand", "21": "Odisha",
    "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra",
    "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala",
    "33": "Tamil Nadu", "34": "Puducherry", "35": "Andaman and Nicobar Islands",
    "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh",
    "97": "Other Territory", "96": "Foreign Country",
}
UT_CODES = {"04", "26", "31", "35", "38"}
ALIASES = {"nct of delhi": "07", "new delhi": "07", "orissa": "21",
           "pondicherry": "34", "j&k": "01", "jammu & kashmir": "01",
           "andaman & nicobar islands": "35", "dnh and dd": "26",
           "daman and diu": "26", "dadra and nagar haveli": "26",
           "foreign": "96", "outside india": "96"}
COMMON_RATES = {Decimal(x) for x in
                ("0", "0.1", "0.25", "1", "1.5", "3", "5", "6", "7.5",
                 "12", "18", "28", "40")}
GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
TITLES = {"tax_invoice": "TAX INVOICE", "quotation": "QUOTATION",
          "proforma": "PROFORMA INVOICE"}

class InputError(Exception):
    pass


def money(v: Decimal) -> Decimal:
    return v.quantize(TWO, rounding=ROUND_HALF_UP)


def dec(v, field: str, default=None) -> Decimal:
    if v is None or v == "":
        if default is None:
            raise InputError(f"{field} is required")
        return Decimal(default)
    try:
        d = Decimal(str(v).replace(",", "").strip())
    except InvalidOperation:
        raise InputError(f"{field} must be a number, got {v!r}")
    if d < 0:
        raise InputError(f"{field} cannot be negative")
    return d


def gstin_check(g: str) -> str | None:
    """Return None if the GSTIN is well formed with a valid check digit."""
    g = g.strip().upper()
    if len(g) != 15:
        return "must be 15 characters"
    if any(c not in GSTIN_CHARS for c in g):
        return "has characters other than A-Z and 0-9"
    if g[:2] not in STATES:
        return f"starts with unknown state code {g[:2]}"
    total = 0
    for i, c in enumerate(g[:14]):
        p = GSTIN_CHARS.index(c) * (2 if i % 2 else 1)
        total += p // 36 + p % 36
    expect = GSTIN_CHARS[(36 - total % 36) % 36]
    if g[14] != expect:
        return f"check digit should be {expect}, not {g[14]}"
    return None


def state_code(value) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    s = str(value).strip()
    if s.isdigit():
        s = s.zfill(2)
        return s if s in STATES else None
    low = s.lower()
    if low in ALIASES:
        return ALIASES[low]
    for code, name in STATES.items():
        if name.lower() == low:
            return code
    return None



ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight",
        "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen",
        "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy",
        "Eighty", "Ninety"]


def _two(n: int) -> str:
    return ONES[n] if n < 20 else f"{TENS[n // 10]} {ONES[n % 10]}".strip()


def _three(n: int) -> str:
    h, r = divmod(n, 100)
    if h and r:
        return f"{ONES[h]} Hundred and {_two(r)}"
    return f"{ONES[h]} Hundred" if h else _two(r)


def _words(n: int) -> str:
    if n == 0:
        return "Zero"
    parts = []
    crore, n = divmod(n, 10_000_000)
    if crore:
        parts.append(f"{_words(crore)} Crore")
    lakh, n = divmod(n, 100_000)
    if lakh:
        parts.append(f"{_two(lakh)} Lakh")
    th, n = divmod(n, 1000)
    if th:
        parts.append(f"{_two(th)} Thousand")
    if n:
        parts.append(_three(n))
    return " ".join(parts)


def amount_in_words(v: Decimal) -> str:
    v = money(v)
    rupees = int(v)
    paise = int((v - rupees) * 100)
    out = f"Rupees {_words(rupees)}"
    if paise:
        out += f" and {_two(paise)} Paise"
    return out + " Only"


def split_rate(rate: Decimal, interstate: bool):
    if interstate:
        return ZERO, ZERO, rate
    half = rate / 2
    return half, half, ZERO


def financial_year(d: date) -> str:
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"


def next_number(counter_file: str, prefix: str, fy: str, pad: int) -> str:
    """Sequential numbering stored in a small JSON file the user keeps."""
    data = {}
    if os.path.exists(counter_file):
        with open(counter_file, encoding="utf-8") as f:
            data = json.load(f)
    key = f"{prefix}/{fy}"
    n = int(data.get(key, 0)) + 1
    data[key] = n
    with open(counter_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return f"{prefix}/{fy}/{n:0{pad}d}"


def parse_date(v, field):
    if not v:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(str(v).strip(), fmt).date()
        except ValueError:
            pass
    raise InputError(f"{field} must be a date like 2026-04-01, got {v!r}")


def compute(inv: dict, counter_file: str | None, dry_run: bool):
    warn = []
    doc_type = inv.get("document_type", "tax_invoice")
    if doc_type not in TITLES:
        raise InputError("document_type must be tax_invoice, quotation or proforma")
    sup = inv.get("supplier") or {}
    buy = inv.get("buyer") or {}
    if not sup.get("name"):
        raise InputError("supplier.name is required")
    if not buy.get("name"):
        raise InputError("buyer.name is required")
    inv_date = parse_date(inv.get("invoice_date"), "invoice_date") or date.today()
    due = parse_date(inv.get("due_date"), "due_date")

    for who, party in (("supplier", sup), ("buyer", buy)):
        g = (party.get("gstin") or "").strip().upper()
        party["gstin"] = g
        if g:
            err = gstin_check(g)
            if err:
                warn.append(f"{who} GSTIN {g} {err}")
    if not sup["gstin"] and doc_type == "tax_invoice":
        warn.append("supplier GSTIN is missing; a tax invoice needs it")

    sup_code = (sup["gstin"][:2] if sup["gstin"][:2] in STATES else None) \
        or state_code(sup.get("state"))
    if not sup_code:
        raise InputError("supplier state is unknown: give supplier.gstin or supplier.state")
    if sup.get("state") and sup["gstin"] and state_code(sup["state"]) not in (None, sup_code):
        warn.append("supplier.state does not match the state in the supplier GSTIN")
    buy_code = (buy["gstin"][:2] if buy["gstin"][:2] in STATES else None) \
        or state_code(buy.get("state"))
    pos_code = state_code(inv.get("place_of_supply")) or buy_code
    if not pos_code:
        raise InputError("place of supply is unknown: give place_of_supply, buyer.gstin or buyer.state")
    interstate = sup_code != pos_code
    if "interstate" in inv:  # explicit override, e.g. SEZ or export
        if bool(inv["interstate"]) != interstate:
            warn.append("interstate was set by hand and differs from the state codes")
        interstate = bool(inv["interstate"])
    intra_label = "UTGST" if (not interstate and pos_code in UT_CODES) else "SGST"

    items = inv.get("items") or []
    if not items:
        raise InputError("at least one item is required")
    inclusive = bool(inv.get("prices_include_tax"))
    lines, summary = [], OrderedDict()
    for i, it in enumerate(items, 1):
        f = f"items[{i}]"
        desc = (it.get("description") or "").strip()
        if not desc:
            raise InputError(f"{f}.description is required")
        q = dec(it.get("quantity"), f + ".quantity", "1")
        price = dec(it.get("unit_price"), f + ".unit_price")
        rate = dec(it.get("gst_rate"), f + ".gst_rate")
        cess_r = dec(it.get("cess_rate"), f + ".cess_rate", "0")
        disc_p = dec(it.get("discount_percent"), f + ".discount_percent", "0")
        if disc_p > 100:
            raise InputError(f"{f}.discount_percent cannot exceed 100")
        if rate not in COMMON_RATES:
            warn.append(f"{f} GST rate {rate}% is not a usual GST rate; check it")
        if inclusive:
            price = price / (1 + (rate + cess_r) / 100)
        gross = price * q
        disc = money(gross * disc_p / 100)
        taxable = money(gross - disc)
        c_r, s_r, i_r = split_rate(rate, interstate)
        c, s, ig = (money(taxable * r / 100) for r in (c_r, s_r, i_r))
        cess = money(taxable * cess_r / 100)
        hsn = str(it.get("hsn") or "").strip()
        if doc_type == "tax_invoice":
            if not hsn:
                warn.append(f"{f} has no HSN/SAC code")
            elif not hsn.isdigit() or len(hsn) < 4:
                warn.append(f"{f} HSN/SAC {hsn} should be at least 4 digits")
        row = dict(sr=i, description=desc, hsn=hsn, quantity=q,
                   unit=(it.get("unit") or "Nos"), unit_price=money(price),
                   discount_percent=disc_p, discount=disc, taxable=taxable,
                   rate=rate, cgst=c, sgst=s, igst=ig, cess=cess,
                   total=money(taxable + c + s + ig + cess))
        lines.append(row)
        key = (hsn or "-", rate)
        agg = summary.setdefault(key, dict(hsn=hsn or "-", rate=rate, taxable=ZERO,
                                           cgst=ZERO, sgst=ZERO, igst=ZERO, cess=ZERO))
        for k in ("taxable", "cgst", "sgst", "igst", "cess"):
            agg[k] += row[k]

    fr = inv.get("freight") or {}
    fr_amt = money(dec(fr.get("amount"), "freight.amount", "0"))
    fr_tax = dict(cgst=ZERO, sgst=ZERO, igst=ZERO)
    if fr_amt:
        fr_rate = dec(fr.get("gst_rate"), "freight.gst_rate", "18")
        c_r, s_r, i_r = split_rate(fr_rate, interstate)
        fr_tax = dict(cgst=money(fr_amt * c_r / 100), sgst=money(fr_amt * s_r / 100),
                      igst=money(fr_amt * i_r / 100))
        key = ("Freight", fr_rate)
        agg = summary.setdefault(key, dict(hsn="Freight", rate=fr_rate, taxable=ZERO,
                                           cgst=ZERO, sgst=ZERO, igst=ZERO, cess=ZERO))
        agg["taxable"] += fr_amt
        for k in fr_tax:
            agg[k] += fr_tax[k]

    t = {k: money(sum((l[k] for l in lines), ZERO)) for k in ("taxable", "cgst", "sgst", "igst", "cess")}
    for k in fr_tax:
        t[k] = money(t[k] + fr_tax[k])
    total_tax = money(t["cgst"] + t["sgst"] + t["igst"] + t["cess"])
    pre = t["taxable"] + fr_amt + total_tax
    round_off = money(pre.quantize(Decimal("1"), rounding=ROUND_HALF_UP) - pre) \
        if inv.get("round_off", True) else ZERO
    grand = money(pre + round_off)

    number = (inv.get("invoice_number") or "").strip()
    fy = financial_year(inv_date)
    if not number:
        num = inv.get("numbering") or {}
        prefix = num.get("prefix") or {"tax_invoice": "INV", "quotation": "QTN", "proforma": "PI"}[doc_type]
        if counter_file and not dry_run:
            number = next_number(counter_file, prefix, num.get("financial_year") or fy,
                                 int(num.get("pad", 4)))
        elif "counter" in num:
            number = f"{prefix}/{num.get('financial_year') or fy}/{int(num['counter']):0{int(num.get('pad', 4))}d}"
        else:
            raise InputError("invoice_number is required (or numbering.counter, or --counter-file)")
    if len(number) > 16 and doc_type == "tax_invoice":
        warn.append(f"invoice number {number} is longer than the 16 characters GST allows")

    return dict(doc_type=doc_type, number=number, date=inv_date, due=due, fy=fy,
                supplier=sup, buyer=buy, ship_to=inv.get("ship_to"),
                sup_code=sup_code, pos_code=pos_code, interstate=interstate,
                intra_label=intra_label, lines=lines, summary=list(summary.values()),
                freight=fr_amt, freight_tax=fr_tax, totals=t, total_tax=total_tax,
                round_off=round_off, grand=grand, words=amount_in_words(grand),
                warnings=warn, inv=inv)



def _s(v):
    return str(v) if isinstance(v, Decimal) else v


def serialize(r: dict) -> dict:
    inv = r["inv"]

    def party(p, code):
        if not p:
            return None
        q = {k: v for k, v in p.items() if k != "logo_path" or v}
        q["state_code"] = code or ""
        q["state_name"] = STATES.get(code, "") if code else ""
        return q

    ship = r["ship_to"]
    ship_code = (state_code(ship.get("state")) or
                 ((ship.get("gstin") or "")[:2] if (ship.get("gstin") or "")[:2] in STATES else None)) if ship else None
    buy_code = (r["buyer"]["gstin"][:2] if r["buyer"]["gstin"][:2] in STATES else None) \
        or state_code(r["buyer"].get("state"))
    t = r["totals"]
    return {
        "ok": True,
        "document_type": r["doc_type"], "title": TITLES[r["doc_type"]],
        "invoice_number": r["number"], "invoice_date": r["date"].strftime("%d-%m-%Y"),
        "due_date": r["due"].strftime("%d-%m-%Y") if r["due"] else "",
        "financial_year": r["fy"], "interstate": r["interstate"],
        "tax_type": "IGST" if r["interstate"] else f"CGST+{r['intra_label']}",
        "intra_label": r["intra_label"],
        "place_of_supply": {"code": r["pos_code"], "name": STATES.get(r["pos_code"], "")},
        "supplier": party(r["supplier"], r["sup_code"]),
        "buyer": party(r["buyer"], buy_code),
        "ship_to": party(ship, ship_code),
        "lines": [{k: _s(v) for k, v in l.items()} for l in r["lines"]],
        "tax_summary": [{k: _s(v) for k, v in g.items()} for g in r["summary"]],
        "taxable_value": _s(t["taxable"]), "freight": _s(r["freight"]),
        "cgst": _s(t["cgst"]), "sgst_or_utgst": _s(t["sgst"]), "igst": _s(t["igst"]),
        "cess": _s(t["cess"]), "total_tax": _s(r["total_tax"]),
        "round_off": _s(r["round_off"]), "grand_total": _s(r["grand"]),
        "amount_in_words": r["words"],
        "extras": {k: inv.get(k) for k in ("copies", "reverse_charge", "po_number", "po_date",
                                           "payment_mode", "transport", "irn", "bank",
                                           "notes", "terms") if inv.get(k) not in (None, "", [], {})},
        "warnings": r["warnings"],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="India GST invoice calculator")
    ap.add_argument("input", help="invoice JSON file, or - for stdin")
    ap.add_argument("--counter-file", help="JSON file that keeps the running invoice counter")
    ap.add_argument("--validate-only", action="store_true",
                    help="check and total only; never advance the counter")
    a = ap.parse_args(argv)
    try:
        raw = sys.stdin.read() if a.input == "-" else open(a.input, encoding="utf-8").read()
        r = compute(json.loads(raw), a.counter_file, a.validate_only)
    except (InputError, json.JSONDecodeError, OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}, indent=2))
        return 2
    print(json.dumps(serialize(r), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
