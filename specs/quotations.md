# Quotations

A quotation is a price offer for a party. It is built and printed exactly like an invoice, but it is **not** a tax invoice and has no accounting effect.

## Behaviour

- Created, edited and deleted from `/quotations/` (sidebar: **Quotations**).
- Uses the same form as an invoice (party, shipping, items, freight, notes, terms). "Due Date" is shown as **Valid Until**.
- Has no draft / issued / cancelled lifecycle: a quotation can be edited, deleted and printed at any time.
- Never deducts stock, never changes a party's balance, cannot receive payments, and is excluded from the invoice list, dashboard, party statements, sales and GST reports and the invoices API.
- PDF is the invoice layout titled **QUOTATION**, with "Quotation No.", "Date of Quotation" and "Valid Until", one copy, no "Original for Recipient" label. File name: `Quotation_<number>_<party>.pdf`.

## Numbering

Quotations have their own series, independent of the invoice counter: `<quotation_prefix>/<financial_year>/<NNNN>` (default `QTN/25-26/0001`). Prefix and next number are set in **Settings → Invoice Settings → Quotation Numbering**. A number that is already taken is skipped automatically.

## Data model

- Stored in the invoice tables. `Invoice.document_type` is `INVOICE` or `QUOTATION`.
- `invoices.models.Quotation` is a proxy of `Invoice`; `Quotation.objects` returns only quotations.
- `Invoice.objects` returns only real invoices, so existing invoice code never sees quotations. `Invoice.all_objects` returns both (used for number-uniqueness checks).
- `InvoiceSettings.quotation_prefix`, `InvoiceSettings.quotation_counter`.

## Code

| Piece | Location |
|---|---|
| Model / managers | `invoices/models.py` |
| `QuotationNumberGenerator`, `QuotationService.create_quotation` | `invoices/services.py` |
| UI views | `invoices/views_quotation_ui.py` |
| URLs (namespace `quotations_ui`) | `invoices/urls_quotation_ui.py` |
| List / detail templates | `invoices/templates/quotations_ui/` |
| Form | `invoices/templates/invoices_ui/invoice_form.html` (`is_quotation`) |
| PDF | `invoices/templates/invoices/pdf_invoice.html` (`is_quotation`) |
