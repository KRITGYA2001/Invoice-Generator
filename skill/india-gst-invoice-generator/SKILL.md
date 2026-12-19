---
name: india-gst-invoice-generator
description: Create GST-compliant Indian tax invoices, quotations and proforma invoices as print-ready A4 HTML (and PDF when WeasyPrint is installed). Works out CGST+SGST, CGST+UTGST or IGST from the place of supply, freight GST, cess, discounts, tax-inclusive prices, round-off, HSN-wise tax summary and amount in words (Indian numbering), and checks GSTIN check digits and the fields a GST invoice needs. Use when the user asks to make, draft or generate an invoice, bill, tax invoice, GST invoice, quotation, estimate or proforma for a sale in India, or to work out GST on a bill.
summary: Turn plain-language order details into a correct, print-ready Indian GST tax invoice in seconds, with the tax maths done by a tested script, not guessed.
version: 1.0.0
tags: [finance-accounting, gst-india, invoicing, tax-invoice, small-business]
keywords: [gst invoice, tax invoice, india, cgst, sgst, igst, utgst, hsn, gstin, quotation, proforma, invoice pdf, amount in words, msme, billing]
use_cases:
  - Generate a GST tax invoice for a B2B sale with the buyer's GSTIN
  - Make a quotation or proforma invoice for a customer
  - Work out CGST/SGST vs IGST for an interstate or intrastate sale
  - Create a bill with freight charges, discounts and round-off
  - Back-calculate GST from tax-inclusive (MRP-style) prices
  - Keep sequential invoice numbers per financial year (INV/26-27/0001)
---

# India GST Invoice Generator

Produce a correct Indian GST invoice from whatever the user tells you: a chat message, a pasted order, a spreadsheet row or an earlier invoice. All tax maths runs in `scripts/gst_calc.py`, so totals are exact to the paisa and repeatable. Never compute GST amounts yourself; always run the script and use its numbers.

## Requires

- Python 3.8 or newer. Both scripts use only the standard library and make no network calls.
- Optional: the `weasyprint` package (PyPI) for direct PDF output. If it is not installed, do not install it without the user's OK. The HTML file prints to PDF from any browser (Print > Save as PDF, A4).

## Files

- `scripts/gst_calc.py` validates the input and computes every amount. Prints JSON.
- `scripts/render_invoice.py` turns that JSON into the invoice HTML (one page per copy) and optional PDF.
- `references/input-schema.md` lists every input field.
- `references/gst-invoice-rules.md` is a short checklist of what a GST invoice needs and how tax type is decided.
- `examples/sample_invoice.json` is a complete worked example (interstate, freight, discount, 2 copies).

## Workflow

1. **Gather the details.** You need, at minimum:
   - Supplier: name, address, and GSTIN (or state, if unregistered or for a quotation).
   - Buyer: name, address, and GSTIN if registered, otherwise their state.
   - Each item: description, HSN/SAC code, quantity, unit, unit price, GST rate.
   - Invoice number, or a numbering prefix (see step 5).
   Ask only for what is missing, in one short message. Reuse supplier details the user gave earlier in the conversation or keeps in a file.
2. **Never invent tax facts.** Do not make up GSTINs, HSN/SAC codes or GST rates. If the user doesn't know a rate or HSN code, say so plainly; you may suggest the usual one, marked as a suggestion for them to confirm with their accountant.
3. **Write the input JSON** following `references/input-schema.md` (start from `examples/sample_invoice.json`). Save it next to where the invoice will go, for example `invoices/INV-0042.json`, so the invoice can be regenerated or corrected later.
4. **Calculate:**
   `python3 scripts/gst_calc.py invoices/INV-0042.json > invoices/INV-0042.calc.json`
   - Exit code 2 means the input has an error (the JSON says which field). Fix it or ask the user, then rerun.
   - Read `warnings`. Each one is something a tax officer or the buyer's accountant could reject (bad GSTIN check digit, missing HSN, unusual GST rate, invoice number over 16 characters, state mismatch). Tell the user about every warning before you finish.
   - Use `--validate-only` to check and total without advancing the counter, for example to show the user the totals first.
5. **Number the invoice.** If the user gives a number, use it as `invoice_number`. Otherwise pass `numbering.prefix` and either `numbering.counter`, or `--counter-file invoice_counter.json`, which keeps the last number per prefix and financial year in the user's folder and gives the next one (`INV/26-27/0043`). Financial year runs April to March and is taken from the invoice date.
6. **Render:**
   `python3 scripts/render_invoice.py invoices/INV-0042.calc.json --out invoices/INV-0042.html --pdf`
   Add `--logo path/to/logo.png` to put a logo in the header. Set `copies` to 2 or 3 in the input for Duplicate for Transporter / Triplicate for Supplier pages.
7. **Report back** in a few lines: the invoice number, taxable value, tax type and amount, grand total, amount in words, the files written, and any warnings. If no PDF was written, say how to print the HTML to PDF.

## How tax type is decided

- The supplier's state comes from the first two digits of their GSTIN (or `supplier.state`).
- Place of supply is `place_of_supply` if given, else the buyer's GSTIN state, else `buyer.state`. For goods moved to another state, set `place_of_supply` to where delivery ends if that differs from the buyer's state.
- Same state: CGST + SGST, each half the rate. In Chandigarh, Ladakh, Lakshadweep, Andaman and Nicobar, and Dadra and Nagar Haveli and Daman and Diu, it is CGST + UTGST.
- Different states: IGST at the full rate. Set `"interstate": true` by hand for exports and supplies to SEZ units.
- Freight & forwarding charges are taxed at `freight.gst_rate` (default 18%) with the same split.

## Editing or correcting an invoice

Change the saved input JSON and rerun both steps with the same `invoice_number`. Do not reuse `--counter-file` for a correction, or it will take a new number. For an issued invoice whose value changes, tell the user that GST law expects a credit or debit note rather than a silent edit.

## Out of scope

Say so if asked. This skill does not generate e-invoice IRNs or QR codes (it prints an IRN, acknowledgement number and date if the user supplies them), does not create e-way bills, does not file returns, and does not make a bill of supply for composition dealers. Its output is a document generator, not tax advice; the user's accountant has the final word on rates and HSN codes.
