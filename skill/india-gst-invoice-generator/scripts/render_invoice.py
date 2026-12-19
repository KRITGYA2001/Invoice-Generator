#!/usr/bin/env python3
"""India GST invoice renderer (step 2 of 2).

Reads the JSON that gst_calc.py prints and writes a print-ready A4 HTML
invoice (one page per copy: Original / Duplicate / Triplicate). With --pdf
it also writes a PDF, but only if WeasyPrint is already installed; it never
installs anything. Standard library only. No network access. The HTML
template is embedded below.

Usage:
  python3 render_invoice.py calc.json --out INV-0042.html [--pdf] [--logo logo.png]

Prints a short JSON result (files written, notes) to stdout.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import os
import sys
from decimal import Decimal, ROUND_HALF_UP

COPY_LABELS = ["Original for Recipient", "Duplicate for Transporter",
               "Triplicate for Supplier"]


def D(v) -> Decimal:
    return Decimal(str(v or "0"))


def inr(v) -> str:
    """Indian digit grouping: 12,34,567.89"""
    v = D(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    neg = v < 0
    whole, frac = f"{abs(v):.2f}".split(".")
    if len(whole) > 3:
        head, tail, groups = whole[:-3], whole[-3:], []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return ("-" if neg else "") + whole + "." + frac


def num(v) -> str:
    return format(D(v).normalize(), "f")


def esc(v) -> str:
    return html.escape("" if v is None else str(v))


def logo_uri(path, notes: list) -> str:
    if not path:
        return ""
    if not os.path.isfile(path):
        notes.append(f"logo file {path} not found; logo left out")
        return ""
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def party_block(label, p):
    if not p:
        return ""
    rows = [f'<div class="lbl">{esc(label)}</div><div class="pname">{esc(p.get("name"))}</div>']
    if p.get("address"):
        rows.append(f'<div class="addr">{esc(p["address"])}</div>')
    if p.get("state_code"):
        rows.append(f"<div>State: {esc(p.get('state_name'))} ({esc(p['state_code'])})</div>")
    if p.get("gstin"):
        rows.append(f"<div><b>GSTIN/UIN:</b> {esc(p['gstin'])}</div>")
    if p.get("phone"):
        rows.append(f"<div>Ph: {esc(p['phone'])}</div>")
    return "".join(rows)


def render(r: dict, copy_label: str, logo: str) -> str:
    x, s = r.get("extras") or {}, r["supplier"]
    it_ = r["interstate"]
    lab = esc(r["intra_label"])
    tax_cols = "<th>IGST</th>" if it_ else f"<th>CGST</th><th>{lab}</th>"
    show_cess = D(r["cess"]) > 0
    show_disc = any(D(l["discount"]) > 0 for l in r["lines"])
    head = ("<tr><th>#</th><th>Description</th><th>HSN/SAC</th><th>Qty</th><th>Unit</th>"
            "<th>Rate</th>" + ("<th>Disc %</th>" if show_disc else "") +
            "<th>Taxable</th><th>GST %</th>" + tax_cols +
            ("<th>Cess</th>" if show_cess else "") + "<th>Amount</th></tr>")

    def taxes(row):
        return f'<td class="r">{inr(row["igst"])}</td>' if it_ else \
            f'<td class="r">{inr(row["cgst"])}</td><td class="r">{inr(row["sgst"])}</td>'

    body = "".join(
        f'<tr><td class="c">{esc(l["sr"])}</td><td>{esc(l["description"])}</td>'
        f'<td class="c">{esc(l["hsn"])}</td><td class="r">{num(l["quantity"])}</td>'
        f'<td class="c">{esc(l["unit"])}</td><td class="r">{inr(l["unit_price"])}</td>'
        + (f'<td class="r">{num(l["discount_percent"])}</td>' if show_disc else "")
        + f'<td class="r">{inr(l["taxable"])}</td><td class="c">{num(l["rate"])}</td>'
        + taxes(l) + (f'<td class="r">{inr(l["cess"])}</td>' if show_cess else "")
        + f'<td class="r">{inr(l["total"])}</td></tr>' for l in r["lines"])
    sum_head = "<tr><th>HSN/SAC</th><th>GST %</th><th>Taxable</th>" + tax_cols + (
        "<th>Cess</th>" if show_cess else "") + "<th>Total tax</th></tr>"
    sum_rows = "".join(
        f'<tr><td class="c">{esc(g["hsn"])}</td><td class="c">{num(g["rate"])}</td>'
        f'<td class="r">{inr(g["taxable"])}</td>{taxes(g)}'
        + (f'<td class="r">{inr(g["cess"])}</td>' if show_cess else "")
        + f'<td class="r">{inr(D(g["cgst"]) + D(g["sgst"]) + D(g["igst"]) + D(g["cess"]))}</td></tr>'
        for g in r["tax_summary"])
    tot = [("Taxable value", r["taxable_value"])]
    if D(r["freight"]):
        tot.append(("Freight &amp; forwarding", r["freight"]))
    tot += [("IGST", r["igst"])] if it_ else [("CGST", r["cgst"]), (lab, r["sgst_or_utgst"])]
    if show_cess:
        tot.append(("Cess", r["cess"]))
    if D(r["round_off"]):
        tot.append(("Round off", r["round_off"]))
    tot_html = "".join(f"<tr><td>{k}</td><td class='r'>{inr(v)}</td></tr>" for k, v in tot)

    meta = [("Invoice No." if r["document_type"] == "tax_invoice" else "Number",
             f"<b>{esc(r['invoice_number'])}</b>"), ("Date", esc(r["invoice_date"]))]
    if r.get("due_date"):
        meta.append(("Due date", esc(r["due_date"])))
    pos = r["place_of_supply"]
    meta.append(("Place of supply", f"{esc(pos['name'])} ({esc(pos['code'])})"))
    if r["document_type"] == "tax_invoice":
        meta.append(("Reverse charge", "Yes" if x.get("reverse_charge") else "No"))
    for k, label in (("po_number", "PO No."), ("po_date", "PO date"), ("payment_mode", "Payment mode")):
        if x.get(k):
            meta.append((label, esc(x[k])))
    tr = x.get("transport") or {}
    for k, label in (("eway_bill", "E-way bill"), ("mode", "Transport"), ("vehicle", "Vehicle No."),
                     ("gr_rr", "GR/RR No."), ("station", "Station")):
        if tr.get(k):
            meta.append((label, esc(tr[k])))
    half = (len(meta) + 1) // 2
    meta_html = "".join(
        "<div class='mcol'>" + "".join(f"<div><span class='ml'>{k}</span>: {v}</div>" for k, v in chunk)
        + "</div>" for chunk in (meta[:half], meta[half:]) if chunk)
    irn = x.get("irn") or {}
    irn_html = ""
    if irn.get("irn"):
        irn_html = (f"<div class='irn'><b>IRN:</b> {esc(irn['irn'])}"
                    + (f" &nbsp; <b>Ack No:</b> {esc(irn['ack_no'])}" if irn.get("ack_no") else "")
                    + (f" &nbsp; <b>Ack Date:</b> {esc(irn['ack_date'])}" if irn.get("ack_date") else "")
                    + "</div>")
    bank = x.get("bank") or {}
    bits = [f"{k}: {esc(bank[f])}" for f, k in (
        ("account_name", "A/c name"), ("bank_name", "Bank"), ("account_number", "A/c No."),
        ("ifsc", "IFSC"), ("branch", "Branch"), ("upi_id", "UPI")) if bank.get(f)]
    bank_html = ("<div class='blk'><b>Bank details</b><br>" + " &nbsp;|&nbsp; ".join(bits)
                 + "</div>") if bits else ""
    terms = x.get("terms") or []
    if isinstance(terms, str):
        terms = [t for t in terms.splitlines() if t.strip()]
    terms_html = ("<div class='blk'><b>Terms &amp; conditions</b><ol>"
                  + "".join(f"<li>{esc(t)}</li>" for t in terms) + "</ol></div>") if terms else ""
    notes_html = f"<div class='blk'><b>Note:</b> {esc(x['notes'])}</div>" if x.get("notes") else ""
    contact = " &nbsp; ".join(v for v in (
        f"Ph: {esc(s['phone'])}" if s.get("phone") else "",
        f"Email: {esc(s['email'])}" if s.get("email") else "",
        f"Web: {esc(s['website'])}" if s.get("website") else "") if v)
    ids = " &nbsp; ".join(v for v in (
        f"<b>GSTIN:</b> {esc(s['gstin'])}" if s.get("gstin") else "",
        f"<b>PAN:</b> {esc(s['pan'])}" if s.get("pan") else "",
        f"<b>Udyam:</b> {esc(s['udyam'])}" if s.get("udyam") else "") if v)
    return TEMPLATE.format(
        title=esc(r["title"]), copy=esc(copy_label),
        logo=f"<img class='logo' src='{logo}' alt=''>" if logo else "",
        sname=esc(s.get("name")), saddr=esc(s.get("address", "")),
        sstate=esc(s.get("state_name")), scode=esc(s.get("state_code")), contact=contact, ids=ids,
        meta=meta_html, irn=irn_html,
        bill=party_block("Bill to", r["buyer"]),
        ship=party_block("Ship to", r.get("ship_to") or r["buyer"]),
        head=head, body=body, sum_head=sum_head, sum_rows=sum_rows,
        totals=tot_html, grand=inr(r["grand_total"]), words=esc(r["amount_in_words"]),
        bank=bank_html, notes=notes_html, terms=terms_html,
        signatory=esc(s.get("signatory") or "Authorised Signatory"),
        rc_note=("<div class='blk'>Tax on this supply is payable on reverse charge.</div>"
                 if x.get("reverse_charge") else ""))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="India GST invoice renderer")
    ap.add_argument("calc", help="JSON printed by gst_calc.py, or - for stdin")
    ap.add_argument("--out", default="invoice.html", help="HTML file to write")
    ap.add_argument("--pdf", action="store_true", help="also write a PDF if WeasyPrint is installed")
    ap.add_argument("--logo", help="logo image file (overrides supplier.logo_path)")
    a = ap.parse_args(argv)
    raw = sys.stdin.read() if a.calc == "-" else open(a.calc, encoding="utf-8").read()
    r = json.loads(raw)
    if not r.get("ok"):
        print(json.dumps({"ok": False, "error": "calc JSON has errors: " + str(r.get("error"))}))
        return 2
    notes, files = [], []
    logo = logo_uri(a.logo or r["supplier"].get("logo_path"), notes)
    copies = max(1, min(3, int((r.get("extras") or {}).get("copies", 1))))
    labels = COPY_LABELS[:copies] if r["document_type"] == "tax_invoice" else [""]
    doc = PAGE.format(title=esc(f"{r['title'].title()} {r['invoice_number']}"), css=CSS,
                      pages="".join(render(r, lab, logo) for lab in labels))
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(doc)
    files.append(os.path.abspath(a.out))
    if a.pdf:
        try:
            from weasyprint import HTML  # optional; this script never installs it
            pdf = os.path.splitext(a.out)[0] + ".pdf"
            HTML(string=doc, base_url=os.getcwd()).write_pdf(pdf)
            files.append(os.path.abspath(pdf))
        except ImportError:
            notes.append("WeasyPrint is not installed, so no PDF was written. Open the HTML file "
                         "in a browser and use Print > Save as PDF (A4).")
    print(json.dumps({"ok": True, "files": files, "notes": notes}, indent=2))
    return 0


# ---------------------------------------------------------------- embedded data
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#000;background:#f3f3f3}
.page{width:210mm;min-height:287mm;margin:10px auto;background:#fff;border:1px solid #000;padding:0;position:relative}
.copy{position:absolute;top:6px;right:10px;font-style:italic;font-size:11px}
.hdr{display:flex;align-items:center;gap:12px;padding:10px 12px;border-bottom:1px solid #000}
.logo{width:70px;height:70px;object-fit:contain}
.hc{flex:1;text-align:center}
.doc{font-size:14px;font-weight:700;letter-spacing:.06em}
.sname{font-size:24px;font-weight:700;margin:2px 0}
.meta{display:flex;border-bottom:1px solid #000}
.mcol{flex:1;padding:6px 10px;line-height:1.6}.mcol+.mcol{border-left:1px solid #000}
.ml{display:inline-block;width:110px}
.irn{padding:5px 10px;border-bottom:1px solid #000;font-size:10.5px;word-break:break-all}
.parties{display:flex;border-bottom:1px solid #000}
.party{flex:1;padding:7px 10px;line-height:1.55}.party+.party{border-left:1px solid #000}
.lbl{font-style:italic;font-weight:700}.pname{font-weight:700;font-size:13px}.addr{white-space:pre-line}
table{width:100%;border-collapse:collapse}
th,td{border:1px solid #000;padding:4px 5px;vertical-align:top}
th{background:#f0f0f0;font-size:11px}
thead{display:table-header-group}tr{page-break-inside:avoid}
.items{border-left:none;border-right:none}.items th:first-child,.items td:first-child{border-left:none}
.items th:last-child,.items td:last-child{border-right:none}
.r{text-align:right}.c{text-align:center}
.foot{display:flex;border-top:1px solid #000}
.fl{flex:1.4;padding:8px 10px}.fr{flex:1;border-left:1px solid #000}
.fr table td{border-left:none;border-right:none;border-top:none}
.grand td{font-weight:700;font-size:14px;border-bottom:none}
.words{padding:6px 10px;border-top:1px solid #000;font-weight:700}
.blk{padding:6px 10px;border-top:1px solid #000;line-height:1.5}.blk ol{padding-left:18px}
.sig{display:flex;justify-content:flex-end;padding:8px 12px;border-top:1px solid #000}
.sig div{text-align:center;min-width:200px}.sig .sp{height:50px}
.sumt{margin-top:6px}
@page{size:A4;margin:8mm}
@media print{body{background:#fff}.page{width:auto;margin:0;border:1px solid #000;min-height:auto;page-break-after:always}.page:last-child{page-break-after:auto}}
"""

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>{css}</style></head><body>{pages}</body></html>
"""

TEMPLATE = """<div class="page">
<div class="copy">{copy}</div>
<div class="hdr">{logo}<div class="hc"><div class="doc">{title}</div>
<div class="sname">{sname}</div><div class="addr">{saddr}</div>
<div>State: {sstate} ({scode})</div><div>{contact}</div><div>{ids}</div></div></div>
<div class="meta">{meta}</div>{irn}
<div class="parties"><div class="party">{bill}</div><div class="party">{ship}</div></div>
<table class="items"><thead>{head}</thead><tbody>{body}</tbody></table>
<div class="foot"><div class="fl"><b>Tax summary</b>
<table class="sumt"><thead>{sum_head}</thead><tbody>{sum_rows}</tbody></table></div>
<div class="fr"><table>{totals}<tr class="grand"><td>Grand total (INR)</td><td class="r">{grand}</td></tr></table></div></div>
<div class="words">{words}</div>{rc_note}{bank}{notes}{terms}
<div class="sig"><div>For {sname}<div class="sp"></div>{signatory}</div></div>
</div>
"""


if __name__ == "__main__":
    sys.exit(main())
