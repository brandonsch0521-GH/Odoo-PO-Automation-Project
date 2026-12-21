
import requests
import json
from getpass import getpass

# connection details, connection setup
url = "https://edu-testing-brandon.odoo.com"
api_key = getpass("Enter your Odoo API key: ")

# authentication, to prove to Odoo our identity
headers = {
    "Authorization": f"bearer {api_key}",
    "Content-Type": "application/json"
}


# Reusable function for Odoo API requests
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


# Request 1: Retrieve purchase order
# what are we requesting for?
po_payload = {
    "domain": [
        ["name", "=", "P00003"],
        ["company_id.name", "=",
         "PrintCraft Sdn Bhd (V2 Practice)"]
    ],
    "fields": [
        "name",
        "partner_id",
        "date_order",
        "currency_id",
        "amount_total",
        "state",
        "order_line",
        "invoice_status",
        "invoice_ids"
    ],
    "limit": 1
}

purchase_orders = call_odoo(
    "purchase.order",
    "search_read",
    po_payload
)

if not purchase_orders:
    print("Purchase order not found.")
    exit()

purchase_order = purchase_orders[0]

print("\n--- PURCHASE ORDER ---")
print(json.dumps(purchase_order, indent=4))


# Request 2: Retrieve purchase order lines

line_payload = {
    "domain": [
        ["order_id", "=", purchase_order["id"]]
    ],
    "fields": [
        "product_id",
        "name",
        "product_qty",
        "price_unit",
        "qty_received",
        "qty_invoiced",
        "qty_to_invoice",
        "price_subtotal"
    ]
}

order_lines = call_odoo(
    "purchase.order.line",
    "search_read",
    line_payload
)

print("\n--- PURCHASE ORDER LINES ---")
print(json.dumps(order_lines, indent=4))
