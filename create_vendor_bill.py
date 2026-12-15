
import requests
import json
from getpass import getpass

url = "https://edu-testing-brandon.odoo.com"
api_key = getpass("Enter your Odoo API key: ")

headers = {
    "Authorization": f"bearer {api_key}",
    "Content-Type": "application/json"
}


# Reusable API function
def call_odoo(model, method, payload):
    endpoint = f"{url}/json/2/{model}/{method}"

    response = requests.post(
        endpoint,
        headers=headers,
        json=payload,
        timeout=30
    )

    if not response.ok:
        print("Error:", response.text)
        response.raise_for_status()

    return response.json()


# STEP 1: Retrieve the purchase order
po_number = "P00006"

purchase_orders = call_odoo(
    "purchase.order",
    "search_read",
    {
        "domain": [
            ["name", "=", po_number],
            ["company_id.name", "=",
             "PrintCraft Sdn Bhd (V2 Practice)"]
        ],
        "fields": [
            "name",
            "partner_id",
            "company_id",
            "amount_total",
            "state",
            "invoice_status",
            "invoice_ids"
        ]
    }
)

if len(purchase_orders) != 1:
    print("Could not identify a unique purchase order.")
    exit()

po = purchase_orders[0]
po_id = po["id"]

print("\n--- PURCHASE ORDER ---")
print(json.dumps(po, indent=4))


# STEP 2: Validate the purchase order
if po["state"] != "purchase":
    print("Purchase order is not confirmed.")
    exit()

if po["invoice_ids"]:
    print("Vendor bill already exists. Stopping.")
    exit()

if po["invoice_status"] != "to invoice":
    print("Purchase order is not ready for billing.")
    exit()


# STEP 3: Retrieve and validate order lines
lines = call_odoo(
    "purchase.order.line",
    "search_read",
    {
        "domain": [
            ["order_id", "=", po_id],
            ["display_type", "=", False]
        ],
        "fields": [
            "product_id",
            "product_qty",
            "qty_received",
            "qty_invoiced",
            "qty_to_invoice",
            "price_unit"
        ]
    }
)

print("\n--- PURCHASE ORDER LINES ---")
print(json.dumps(lines, indent=4))

if not lines or not all(
    line["qty_to_invoice"] > 0
    and line["qty_received"] >= line["product_qty"]
    and line["qty_invoiced"] == 0
    for line in lines
):
    print("Order lines do not meet billing requirements.")
    exit()


# STEP 4: Confirm before creating the bill
print("\n--- BILL CREATION PREVIEW ---")
print("Purchase Order:", po["name"])
print("Vendor:", po["partner_id"][1])
print("PO Total:", po["amount_total"])

confirmation = input(
    "\nCreate draft vendor bill? (yes/no): "
)

if confirmation.strip().lower() != "yes":
    print("Operation cancelled.")
    exit()


# STEP 5: Create the vendor bill
result = call_odoo(
    "purchase.order",
    "action_create_invoice",
    {
        "ids": [po_id]
    }
)

print("\n--- API RESULT ---")
print(json.dumps(result, indent=4))


# STEP 6: Retrieve newly linked vendor bills
updated_po = call_odoo(
    "purchase.order",
    "read",
    {
        "ids": [po_id],
        "fields": [
            "invoice_status",
            "invoice_ids"
        ]
    }
)[0]

bill_ids = updated_po["invoice_ids"]

if not bill_ids:
    print("No linked vendor bill found.")
    exit()


# STEP 7: Verify the created vendor bill
bills = call_odoo(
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

print("\n--- VENDOR BILL VERIFICATION ---")
print(json.dumps(bills, indent=4))

if all(
    bill["state"] == "draft"
    and bill["move_type"] == "in_invoice"
    for bill in bills
):
    print("\nSUCCESS: Draft vendor bill created!")
else:
    print("\nReview the returned accounting records.")
