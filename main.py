
import base64
import re
import json
import requests
import pdfplumber

from pathlib import Path
from getpass import getpass
from decimal import Decimal
from collections import Counter
from datetime import datetime
from googleapiclient.discovery import build

from test_gmail_connection import authenticate_gmail
""" 
The main file to run and everything is integrated.
"""

# ==========================================
# CONFIGURATION
# ==========================================

ODOO_URL = "https://edu-testing-brandon.odoo.com"
COMPANY_ID = 5

DOWNLOAD_FOLDER = Path("downloads")
DOWNLOAD_FOLDER.mkdir(exist_ok=True)


def number(value):
    return Decimal(str(value).replace(",", ""))


# ==========================================
# 1. RETRIEVE EMAIL AND DOWNLOAD PDF
# ==========================================

def download_po_pdf(po_number):

    credentials = authenticate_gmail()

    service = build(
        "gmail",
        "v1",
        credentials=credentials
    )

    query = (
        f'subject:"Order (Ref {po_number})" '
        'has:attachment filename:pdf'
    )

    results = service.users().messages().list(
        userId="me",
        q=query,
        maxResults=20
    ).execute()

    messages = results.get("messages", [])

    if results.get("nextPageToken"):
        raise ValueError("Too many matching emails.")

    if not messages:
        raise ValueError("No matching PO email found.")

    candidates = []

    def inspect_parts(part, message_id):

        filename = part.get("filename", "")
        mime_type = part.get("mimeType", "")
        body = part.get("body", {})

        expected_filename = (
            f"Purchase Order - {po_number}.pdf"
        )

        if (
            filename.replace("–", "-") == expected_filename
            and mime_type == "application/pdf"
        ):
            candidates.append((message_id, body))

        for child in part.get("parts", []):
            inspect_parts(child, message_id)

    for item in messages:

        message = service.users().messages().get(
            userId="me",
            id=item["id"],
            format="full"
        ).execute()

        inspect_parts(
            message["payload"],
            message["id"]
        )

    if len(candidates) != 1:
        raise ValueError(
            "Expected exactly one matching PDF. "
            "Manual review required."
        )

    message_id, body = candidates[0]

    attachment_id = body.get("attachmentId")

    if attachment_id:

        attachment = (
            service.users().messages().attachments().get(
                userId="me",
                messageId=message_id,
                id=attachment_id
            ).execute()
        )

        data = attachment["data"]

    else:
        data = body["data"]

    data += "=" * (-len(data) % 4)

    file_data = base64.urlsafe_b64decode(data)

    if not file_data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF attachment.")

    pdf_path = (
        DOWNLOAD_FOLDER /
        f"Purchase Order - {po_number}.pdf"
    )

    pdf_path.write_bytes(file_data)

    print("Email retrieved successfully.")
    print("PDF downloaded:", pdf_path)

    return pdf_path


# ==========================================
# 2. EXTRACT RAW PDF TEXT
# ==========================================

def extract_pdf_text(pdf_path):

    with pdfplumber.open(pdf_path) as pdf:

        pages = [
            page.extract_text() or ""
            for page in pdf.pages
        ]

    text = "\n\n".join(pages)

    if not text.strip():
        raise ValueError("PDF text extraction failed.")

    pdf_path.with_suffix(".txt").write_text(
        text,
        encoding="utf-8"
    )

    print("PDF text extracted successfully.")

    return text


# ==========================================
# 3. PARSE STRUCTURED PO DATA
# ==========================================

def parse_po_data(text):

    po_match = re.search(
        r"Purchase Order\s*#(P\d+)",
        text
    )

    vendor_match = re.search(
        r"^Shipping address[ \t]+(.+)$",
        text,
        re.MULTILINE
    )

    date_match = re.search(
        r"Order Date:[ \t]*Expected Arrival:[ \t]*\n"
        r"(?:[^\n]*?[ \t]+)?"
        r"(\d{2}/\d{2}/\d{4})[ \t]+"
        r"(\d{2}/\d{2}/\d{4})[ \t]*$",
        text,
        re.MULTILINE
    )

    total_match = re.search(
        r"^Total[ \t]+RM[ \t]+([\d,]+\.\d{2})$",
        text,
        re.MULTILINE
    )

    product_pattern = (
        r"^(.+?)[ \t]+"
        r"([\d,]+\.\d{2})[ \t]+"
        r"Units[ \t]+"
        r"([\d,]+\.\d{2})[ \t]+"
        r"(\d+(?:\.\d+)?)%[ \t]+"
        r"(?:0(?:\.0+)?%(?:[ \t]+NA)?[ \t]+)?"
        r"RM[ \t]+([\d,]+\.\d{2})[ \t]*$"
    )

    product_matches = re.findall(
        product_pattern,
        text,
        re.MULTILINE
    )

    print("\n--- PARSER DEBUGGING ---")

    print("PO number:", po_match)
    print("Vendor:", vendor_match)
    print("Dates:", date_match)
    print("Total amount:", total_match)
    print("Product matches:", product_matches)
    if not all([
        po_match,
        vendor_match,
        date_match,
        total_match,
        product_matches
    ]):
        raise ValueError(
            "Required document information missing."
        )

    products = []
    subtotals = []

    for match in product_matches:

        description, quantity, price, discount, amount = match

        subtotal = number(amount)
        subtotals.append(subtotal)

        products.append({
            "description": description.strip(),
            "quantity": float(number(quantity)),
            "unit_of_measure": "Units",
            "unit_price": float(number(price)),
            "discount_percent": float(discount),
            "subtotal": float(subtotal)
        })

    total_amount = number(total_match.group(1))

    if sum(subtotals) != total_amount:
        raise ValueError("Document totals do not match.")

    def format_date(value):
        return datetime.strptime(
            value, "%m/%d/%Y"
        ).strftime("%Y-%m-%d")

    document = {
        "document_type": "purchase_order",
        "purchase_order": po_match.group(1),
        "vendor": vendor_match.group(1).strip(),
        "order_date": format_date(date_match.group(1)),
        "expected_arrival": format_date(date_match.group(2)),
        "currency": "MYR",
        "products": products,
        "total_amount": float(total_amount)
    }

    print("Structured PO data generated.")

    return document


# ==========================================
# 4. ODOO API CLIENT
# ==========================================

def call_odoo(api_key, model, method, payload):

    endpoint = (
        f"{ODOO_URL}/json/2/{model}/{method}"
    )

    headers = {
        "Authorization": f"bearer {api_key}",
        "Content-Type": "application/json"
    }

    response = requests.post(
        endpoint,
        headers=headers,
        json=payload,
        timeout=30
    )

    if not response.ok:
        print("Odoo API error:", response.text)
        response.raise_for_status()

    return response.json()


# ==========================================
# 5. RETRIEVE ODOO PURCHASE ORDER
# ==========================================

def get_odoo_po(api_key, po_number):

    records = call_odoo(
        api_key,
        "purchase.order",
        "search_read",
        {
            "domain": [
                ["name", "=", po_number],
                ["company_id", "=", COMPANY_ID]
            ],
            "fields": [
                "name",
                "partner_id",
                "currency_id",
                "amount_total",
                "state",
                "invoice_status",
                "invoice_ids"
            ]
        }
    )

    if len(records) != 1:
        raise ValueError(
            "Could not identify a unique PO."
        )

    po = records[0]

    lines = call_odoo(
        api_key,
        "purchase.order.line",
        "search_read",
        {
            "domain": [
                ["order_id", "=", po["id"]],
                ["display_type", "=", False]
            ],
            "fields": [
                "product_id",
                "product_qty",
                "price_unit",
                "discount",
                "price_subtotal",
                "qty_received",
                "qty_invoiced",
                "qty_to_invoice"
            ]
        }
    )

    print("Matching Odoo PO retrieved.")

    return po, lines


# ==========================================
# 6. VALIDATE DOCUMENT AGAINST ODOO
# ==========================================

def validate_document(document, po, lines):

    checks = {
        "PO number":
            document["purchase_order"] == po["name"],

        "Vendor":
            document["vendor"] == po["partner_id"][1],

        "Currency":
            document["currency"] == po["currency_id"][1],

        "Total amount":
            number(document["total_amount"]) ==
            number(po["amount_total"]),

        "Number of product lines":
            len(document["products"]) == len(lines)
    }

    pdf_products = Counter(
        (
            p["description"].strip(),
            number(p["quantity"]),
            number(p["unit_price"]),
            number(p["discount_percent"]),
            number(p["subtotal"])
        )
        for p in document["products"]
    )

    odoo_products = Counter(
        (
            line["product_id"][1].strip(),
            number(line["product_qty"]),
            number(line["price_unit"]),
            number(line["discount"]),
            number(line["price_subtotal"])
        )
        for line in lines
    )

    checks["Product details"] = (
        pdf_products == odoo_products
    )

    for field, passed in checks.items():

        status = "PASS" if passed else "FAIL"

        print(f"[{status}] {field}")

    if not all(checks.values()):
        raise ValueError(
            "Document mismatch. Manual review required."
        )

    print("Document validation successful.")


# ==========================================
# 7. CHECK BILLING ELIGIBILITY
# ==========================================

def check_billing_eligibility(po, lines):

    if po["invoice_ids"]:
        raise ValueError(
            "Vendor bill already exists."
        )

    if po["state"] != "purchase":
        raise ValueError(
            "Purchase order is not confirmed."
        )

    if po["invoice_status"] != "to invoice":
        raise ValueError(
            "Purchase order is not ready for billing."
        )

    if not lines or not all(
        number(line["qty_received"]) ==
            number(line["product_qty"])
        and number(line["qty_invoiced"]) == 0
        and number(line["qty_to_invoice"]) ==
            number(line["product_qty"])
        and number(line["product_qty"]) > 0
        for line in lines
    ):
        raise ValueError(
            "Billing quantity requirements not satisfied."
        )

    print("Purchase order is eligible for draft billing.")


# ==========================================
# 8. CREATE AND VERIFY VENDOR BILL
# ==========================================

def create_vendor_bill(api_key, po):

    payload = {
        "ids": [po["id"]]
    }

    call_odoo(
        api_key,
        "purchase.order",
        "action_create_invoice",
        payload
    )

    updated_po = call_odoo(
        api_key,
        "purchase.order",
        "read",
        {
            "ids": [po["id"]],
            "fields": ["invoice_ids"]
        }
    )[0]

    bill_ids = updated_po["invoice_ids"]

    if not bill_ids:
        raise ValueError("No linked vendor bill found.")

    bills = call_odoo(
        api_key,
        "account.move",
        "read",
        {
            "ids": bill_ids,
            "fields": [
                "name",
                "partner_id",
                "move_type",
                "state",
                "invoice_origin",
                "amount_total",
                "payment_state"
            ]
        }
    )

    print(json.dumps(bills, indent=4))

    if len(bills) != 1:
        raise ValueError("Review unexpected bill count.")

    bill = bills[0]

    if not (
        bill["state"] == "draft"
        and bill["move_type"] == "in_invoice"
        and bill["invoice_origin"] == po["name"]
        and bill["partner_id"][0] == po["partner_id"][0]
        and number(bill["amount_total"]) ==
            number(po["amount_total"])
    ):
        raise ValueError(
            "Bill created but verification requires review."
        )

    return bill


# ==========================================
# 9. MAIN AUTOMATION PIPELINE
# ==========================================

def main():

    print("=" * 50)
    print("ODOO PO-TO-VENDOR-BILL AUTOMATION")
    print("PRACTICE DATABASE PROTOTYPE")
    print("=" * 50)

    po_number = input(
        "Enter purchase order number: "
    ).strip().upper()

    if not re.fullmatch(r"P\d+", po_number):
        raise ValueError("Invalid PO reference.")

    print("\n[1/8] Retrieving email and PDF...")
    pdf_path = download_po_pdf(po_number)

    print("\n[2/8] Extracting PDF text...")
    text = extract_pdf_text(pdf_path)

    print("\n[3/8] Generating structured data...")
    document = parse_po_data(text)

    if document["purchase_order"] != po_number:
        raise ValueError("Unexpected PO in attachment.")

    json_path = pdf_path.with_suffix(".json")

    json_path.write_text(
        json.dumps(document, indent=4),
        encoding="utf-8"
    )

    print(json.dumps(document, indent=4))

    print("\n[4/8] Retrieving Odoo purchase order...")

    api_key = getpass("Enter Odoo API key: ")

    po, lines = get_odoo_po(
        api_key,
        document["purchase_order"]
    )

    print("\n[5/8] Validating document...")
    validate_document(document, po, lines)

    print("\n[6/8] Checking billing eligibility...")
    check_billing_eligibility(po, lines)

    print("\n--- BILL CREATION PREVIEW ---")
    print("PO:", po["name"])
    print("Vendor:", po["partner_id"][1])
    print("Total:", po["amount_total"])
    print("Currency:", po["currency_id"][1])

    print(
        "\nThis is a PO-based practice demonstration, "
        "not a verified supplier invoice."
    )

    confirmation = input(
        "Create practice draft vendor bill? (yes/no): "
    )

    if confirmation.strip().lower() != "yes":
        print("Operation cancelled.")
        return

    # Recheck before performing the write operation
    po, lines = get_odoo_po(api_key, po_number)
    validate_document(document, po, lines)
    check_billing_eligibility(po, lines)

    print("\n[7/8] Creating draft vendor bill...")

    bill = create_vendor_bill(api_key, po)

    print("\n[8/8] Vendor bill verified.")

    print("\n" + "=" * 50)
    print("SUCCESS: AUTOMATION COMPLETED")
    print("Purchase Order:", po["name"])
    print("Vendor Bill ID:", bill["id"])
    print("Bill Amount:", bill["amount_total"])
    print("Bill Status:", bill["state"])
    print("=" * 50)


if __name__ == "__main__":

    try:
        main()

    except Exception as error:
        print("\nPIPELINE STOPPED:", error)
        print(
            "Check Odoo before retrying if bill "
            "creation was attempted."
        )
        raise SystemExit(1)
