# Input schema for gst_calc.py

One JSON object. Only the fields marked **required** must be present. Amounts are in rupees; numbers may be given as numbers or strings ("1,250.50" is fine). Dates accept `2026-12-19`, `19-12-2026`, `19/12/2026` or `19.12.2026`.

## Top level

| Field | Type | Notes |
|---|---|---|
| `document_type` | string | `tax_invoice` (default), `quotation` or `proforma`. Copy labels are printed only on tax invoices. |
| `invoice_number` | string | Use exactly this number. GST allows at most 16 characters, unique per financial year. |
| `numbering` | object | Used when `invoice_number` is empty: `prefix` (default `INV`, `QTN`, `PI` by type), `counter` (int), `financial_year` (default from invoice date, e.g. `26-27`), `pad` (digits, default 4). Gives `INV/26-27/0042`. With `--counter-file`, `counter` is ignored and the next number is taken from the file. |
| `invoice_date` | date | Default: today. |
| `due_date` | date | Optional. |
| `copies` | int 1-3 | Tax invoice pages: Original for Recipient, Duplicate for Transporter, Triplicate for Supplier. |
| `supplier` | object | **required**, see Party. `name` required; `gstin` or `state` required. |
| `buyer` | object | **required**, see Party. `name` required; `gstin` or `state` required unless `place_of_supply` is given. |
| `ship_to` | object | Optional Party, when goods go to a different address. |
| `place_of_supply` | string | State name or 2-digit code. Default: buyer's GSTIN state, then `buyer.state`. |
| `interstate` | bool | Override the automatic decision (exports, SEZ). The script warns if it differs from the state codes. |
| `reverse_charge` | bool | Prints "Reverse charge: Yes" and a reverse-charge line. Tax is still shown. |
| `prices_include_tax` | bool | If true, `unit_price` includes GST and cess; the taxable price is backed out. |
| `items` | array | **required**, at least one Item. |
| `freight` | object | `amount`, `gst_rate` (default 18). Added after items and taxed with the same split. |
| `round_off` | bool | Default true: round the grand total to the nearest rupee and show the round-off line. |
| `po_number`, `po_date`, `payment_mode` | string | Printed in the header block if present. |
| `transport` | object | `eway_bill`, `mode`, `vehicle`, `gr_rr`, `station`. Printed if present. |
| `irn` | object | `irn`, `ack_no`, `ack_date` from the e-invoice portal, printed as given. This skill does not generate them. |
| `bank` | object | `account_name`, `bank_name`, `account_number`, `ifsc`, `branch`, `upi_id`. |
| `notes` | string | One note line. |
| `terms` | array or string | Terms and conditions; a string is split on new lines. |

## Party (`supplier`, `buyer`, `ship_to`)

| Field | Notes |
|---|---|
| `name` | Legal or trade name. |
| `address` | Multi-line string; `\n` breaks lines. Include city and PIN. |
| `state` | State or UT name ("Delhi", "Tamil Nadu") or code ("07"). |
| `gstin` | 15 characters. Its check digit is verified; a bad one is a warning, not an error. |
| `phone`, `email`, `website` | Optional, supplier header shows them. |
| `pan`, `udyam` | Supplier only, optional. |
| `signatory` | Supplier only; text under the signature line (default "Authorised Signatory"). |
| `logo_path` | Supplier only; local image file. `render_invoice.py --logo` overrides it. |

## Item

| Field | Notes |
|---|---|
| `description` | **required**. |
| `hsn` | HSN (goods) or SAC (services) code. Missing or under 4 digits is a warning on tax invoices. |
| `quantity` | Default 1. Decimals allowed. |
| `unit` | Default `Nos`. E.g. Kg, Mtr, Box, Hrs, Job. |
| `unit_price` | **required**. Before tax, unless `prices_include_tax`. |
| `gst_rate` | **required**. Total GST percent (e.g. 18), not the CGST half. Unusual rates give a warning. |
| `cess_rate` | Percent of taxable value. Default 0. |
| `discount_percent` | Per-line discount, 0-100. Default 0. |

## Output of gst_calc.py

`ok`, `document_type`, `title`, `invoice_number`, `invoice_date`, `due_date`, `financial_year`, `interstate`, `tax_type` (`IGST`, `CGST+SGST` or `CGST+UTGST`), `place_of_supply` {code, name}, `supplier`, `buyer`, `ship_to` (with `state_code`, `state_name`), `lines` (per line: taxable, cgst, sgst, igst, cess, total), `tax_summary` (grouped by HSN and rate), `taxable_value`, `freight`, `cgst`, `sgst_or_utgst`, `igst`, `cess`, `total_tax`, `round_off`, `grand_total`, `amount_in_words`, `extras` (pass-through fields for the renderer), `warnings`.

On error: `{"ok": false, "error": "..."}` and exit code 2.
