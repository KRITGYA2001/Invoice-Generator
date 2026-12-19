# GST invoice checklist (India)

A working summary for drafting invoices, based on the CGST Act and Rule 46 of the CGST Rules, 2017. Rates, thresholds and notifications change; the user's accountant or the official GST portal has the final word.

## What a tax invoice should show

- Supplier name, address and GSTIN.
- A serial invoice number, at most 16 characters (letters, digits, `-` and `/`), unique within the financial year (April to March).
- Date of issue.
- Buyer name, address and GSTIN/UIN if registered.
- For an unregistered buyer, name, address and state when the taxable value is ₹50,000 or more, or on request.
- HSN code for goods or SAC for services. Common practice: at least 4 digits for businesses with annual turnover up to ₹5 crore, 6 digits above that.
- Description, quantity and unit of each item.
- Total value, and taxable value after any discount.
- Tax rate and amount for each of CGST, SGST/UTGST, IGST and cess.
- Place of supply with the state name and code, for interstate supplies.
- Delivery address, if different from the place of supply.
- Whether tax is payable on reverse charge.
- Signature or digital signature of the supplier or an authorised representative.

The generator prints all of these from the input and warns when key ones are missing.

## Copies

For goods: Original for Recipient, Duplicate for Transporter, Triplicate for Supplier. For services: Original and Duplicate (set `copies` to 2).

## CGST + SGST/UTGST or IGST

- Compare the supplier's state code with the place of supply's code.
- Same: intrastate, so CGST + SGST at half the rate each. In UTs without a legislature (Chandigarh 04, Dadra and Nagar Haveli and Daman and Diu 26, Lakshadweep 31, Andaman and Nicobar 35, Ladakh 38) the second half is UTGST. Delhi (07), Puducherry (34) and Jammu and Kashmir (01) use SGST.
- Different: interstate, so IGST at the full rate.
- Exports and supplies to SEZ units are treated as interstate (zero-rated under LUT or with IGST). Set `interstate: true`.
- Place of supply for goods is usually where the movement of goods ends; for most services to a registered buyer, the buyer's location.

## GSTIN format

15 characters: 2-digit state code, 10-character PAN, entity number, `Z` (by default), then a check character computed with a mod-36 algorithm. The script verifies the check character. A valid check digit proves the format only, not that the GSTIN is active; that needs the GST portal.

## Other documents

- **Quotation / estimate / proforma:** not tax invoices; no copy labels, numbering usually separate (`QTN/26-27/0001`, `PI/26-27/0001`).
- **Bill of supply:** for composition dealers or fully exempt supplies, with no tax shown. Not produced by this skill.
- **Credit / debit note:** for changing the value of an issued invoice. Not produced by this skill.
- **E-invoice (IRN):** mandatory above the notified turnover threshold; the IRN and signed QR come from the Invoice Registration Portal. This skill only prints an IRN the user supplies.

## Amount in words

Indian numbering: Thousand, Lakh (1,00,000), Crore (1,00,00,000), with paise if any, e.g. "Rupees Forty Five Thousand Six Hundred and Thirty Seven Only".
