
import json
import requests

from pathlib import Path
from getpass import getpass
from decimal import Decimal
from collections import Counter


# STEP 1: Load extracted PDF data
json_path = Path(
    "downloads/Purchase Order - P00003.json"
)

if not json_path.is_file():
    raise SystemExit("Extracted JSON file not found.")

document = json.loads(
    json_path.read_text(encoding="utf-8"),
    parse_float=Decimal
)

po_number = document["purchase_order"]

print("Extracted PO number:", po_number)


# STEP 2: Connect to Odoo
url = "https://edu-testing-brandon.odoo.com"

api_key = getpass("Enter your Odoo API key: ")

headers = {
    "Authorization": f"bearer {api_key}",
    "Content-Type": "application/json"
}


def call_odoo(model, method, payload):

    endpoint = f"{url}/json/2/{model}/{method}"

    response = requests.post(
        endpoint,
        headers=headers,
        json=payload,
        timeout=30
    )

    if not response.ok:
        print(response.text)
        response.raise_for_status()

    return response.json()


# STEP 3: Find the corresponding purchase order
purchase_orders = call_odoo(
    "purchase.order",
    "search_read",
    {
        "domain": [
            ["name", "=", po_number],
            ["company_id", "=", 5]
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

if len(purchase_orders) != 1:
    raise SystemExit(
        "Could not identify a unique purchase order."
    )

po = purchase_orders[0]


# STEP 4: Retrieve Odoo purchase order lines
odoo_lines = call_odoo(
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


# STEP 5: Prepare validation function
validation_results = []


def compare(field, extracted, expected):

    matched = extracted == expected

    validation_results.append(matched)

    status = "PASS" if matched else "FAIL"

    print(f"[{status}] {field}")
    print("   Extracted:", extracted)
    print("   Odoo:", expected)


def number(value):
    return Decimal(str(value))


# STEP 6: Validate general PO information
print("\n--- PURCHASE ORDER VALIDATION ---")

compare(
    "PO Number",
    document["purchase_order"],
    po["name"]
)

compare(
    "Vendor",
    document["vendor"],
    po["partner_id"][1]
)

compare(
    "Currency",
    document["currency"],
    po["currency_id"][1]
)

compare(
    "Total Amount",
    number(document["total_amount"]),
    number(po["amount_total"])
)


# STEP 7: Validate product information
print("\n--- PRODUCT VALIDATION ---")

compare(
    "Number of product lines",
    len(document["products"]),
    len(odoo_lines)
)

# Build comparable product records
pdf_products = Counter(
    (
        product["description"].strip(),
        number(product["quantity"]),
        number(product["unit_price"]),
        number(product["discount_percent"]),
        number(product["subtotal"])
    )
    for product in document["products"]
)

odoo_products = Counter(
    (
        line["product_id"][1].strip(),
        number(line["product_qty"]),
        number(line["price_unit"]),
        number(line["discount"]),
        number(line["price_subtotal"])
    )
    for line in odoo_lines
)

compare(
    "Product details",
    pdf_products,
    odoo_products
)


# STEP 8: Display validation result
print("\n--- VALIDATION SUMMARY ---")

if all(validation_results):
    print("SUCCESS: PDF data matches Odoo PO.")
else:
    raise SystemExit(
        "FAILED: Data mismatch. Manual review required."
    )


# STEP 9: Check billing eligibility
print("\n--- BILLING ELIGIBILITY ---")

print("Purchase Order:", po["name"])
print("Order Status:", po["state"])
print("Invoice Status:", po["invoice_status"])
print("Existing Vendor Bills:", po["invoice_ids"])

if po["invoice_ids"]:
    print("BLOCKED: Vendor bill already exists.")

elif po["state"] != "purchase":
    print("BLOCKED: Purchase order is not confirmed.")

elif po["invoice_status"] != "to invoice":
    print("BLOCKED: Purchase order is not ready for billing.")

elif not odoo_lines or not all(
    number(line["qty_to_invoice"]) > 0
    and number(line["qty_received"]) ==
        number(line["product_qty"])
    and number(line["qty_invoiced"]) == 0
    for line in odoo_lines
):
    print("BLOCKED: Quantity requirements not satisfied.")

else:
    print("ELIGIBLE: PO is ready for draft bill preparation.")


print("\nValidation completed. No records modified.")
