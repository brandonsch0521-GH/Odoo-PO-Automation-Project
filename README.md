# Odoo PO-to-Vendor Bill Automation

> **Status:** Working MVP / internship practice prototype. Requirements are subject to supervisor feedback.

## Overview

This project integrates Gmail and Odoo using Python to reduce manual document processing and draft vendor bill creation. It retrieves a purchase order (PO) email, downloads its PDF attachment, extracts purchasing information, validates it against an existing Odoo purchase order, and creates a linked draft vendor bill after user confirmation.

## Workflow

```mermaid
flowchart TD
    A[Gmail PO email] --> B[Gmail API: retrieve email and PDF]
    B --> C[pdfplumber: extract text]
    C --> D[Regex: parse fields into JSON]
    D --> E[Odoo JSON-2 API: retrieve PO and order lines]
    E --> F{Data matches and PO is eligible?}
    F -- No --> G[Stop for manual review]
    F -- Yes --> H{User confirms?}
    H -- No --> I[Cancel]
    H -- Yes --> J[Recheck validation and eligibility]
    J --> K[Odoo: action_create_invoice]
    K --> L[Verify linked draft vendor bill]
```

## Technologies

- Python 3, `requests`, `pdfplumber`, Regex and JSON
- Gmail API with OAuth 2.0 (read-only)
- Odoo JSON-2 API with an RPC-scoped API key
- Odoo models: `purchase.order`, `purchase.order.line`, `account.move`

## Project structure

| File                        | Purpose                               |
| --------------------------- | ------------------------------------- |
| `test_connection.py`        | Test Odoo API connectivity            |
| `get_purchase_order.py`     | Retrieve PO details and product lines |
| `create_vendor_bill.py`     | Test draft vendor bill creation       |
| `test_gmail_connection.py`  | Authenticate with Gmail               |
| `get_po_email.py`           | Search for and retrieve PO emails     |
| `download_po_attachment.py` | Download PDF attachments              |
| `extract_po_text.py`        | Extract raw PDF text                  |
| `parse_po_data.py`          | Convert text into structured JSON     |
| `validate_po_data.py`       | Compare document data with Odoo       |
| `main.py`                   | Run the integrated workflow           |
| `downloads/`                | Local PDF, TXT and JSON files         |

## Setup

From the project root on macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install requests pdfplumber google-api-python-client google-auth-httplib2 google-auth-oauthlib
```

1. Enable Gmail API in Google Cloud, configure OAuth consent and add your test account if using External/Testing mode.
2. Configure the `https://www.googleapis.com/auth/gmail.readonly` scope and create a Desktop app OAuth client. Save its downloaded configuration as `credentials.json` in the project root.
3. Generate an RPC-scoped Odoo API key and ensure your practice database permits API access and bill creation.
4. Check `ODOO_URL` and `COMPANY_ID` in `main.py` against your practice environment. The prototype currently targets one company.
5. Run `python test_gmail_connection.py` to authorize Gmail and generate `token.json`. Run `python test_connection.py` to check Odoo connectivity (its sample PO must exist in your database).

## Usage

Prepare a fresh confirmed PO in the practice database, send its PO email and PDF to the authorized Gmail mailbox, and validate the full stock receipt. Leave the vendor bill uncreated.

```bash
python main.py
```

Enter the PO reference and Odoo API key when prompted. Review the extracted data and bill preview, then enter `yes` to create the draft bill. Verify the result under **Accounting > Vendors > Bills**. Do not post or pay the bill as part of this test.

## Validation and safeguards

- Match PO reference, supplier, currency, total and product details against Odoo.
- Require a confirmed PO, full receipt, billable quantities and no existing linked vendor bill.
- Stop on missing or mismatched document data.
- Require user confirmation and recheck eligibility before creation.
- Verify the resulting draft bill, supplier, origin and total.

## Prototype result

| Test   | Observed result                                                              |
| ------ | ---------------------------------------------------------------------------- |
| P00003 | Document matched Odoo; existing bill detected and billing blocked            |
| P00006 | Standalone API test created draft bill ID 23 (RM2,550)                       |
| P00007 | Exposed Regex limitations involving buyer and tax formatting; parser revised |
| P00008 | End-to-end success: draft bill ID 24 (RM6,100), not paid                     |

## Current limitations / future work

- [ ] Test duplicate prevention in the integrated pipeline and additional negative scenarios.
- [ ] Improve parsing for different document layouts, taxes and multiple product lines.
- [ ] Support actual supplier invoices, including invoice date and reference.
- [ ] Explore automatic email detection and scheduled/event-driven execution.
- [ ] Improve multi-company support and concurrency-safe duplicate prevention.
- [ ] Confirm whether automatic PO acknowledgement is required by the supervisor.

The current prototype uses an outgoing PO as a controlled demonstration input, not as evidence of a supplier's request for payment. It requires manual initiation, PO reference input and approval. It does not automate receipt validation, bill posting or payment. It is not production-ready.

## Security

Never commit API keys, OAuth credentials, tokens or purchasing documents. Include these entries in `.gitignore`:

```gitignore
credentials.json
token.json
.env
.venv/
__pycache__/
downloads/
```

Use a dedicated test mailbox where possible, and redact portal access tokens from logs and screenshots.
