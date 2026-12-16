
import re
import json
from pathlib import Path
from datetime import datetime
from decimal import Decimal


# STEP 1: Read the extracted text file
text_path = Path(
    "downloads/Purchase Order - P00003.txt"
)

if not text_path.is_file():
    raise SystemExit("Extracted text file not found.")

text = text_path.read_text(encoding="utf-8")


# STEP 2: Extract purchase order number
po_match = re.search(
    r"Purchase Order\s*#(P\d+)",
    text
)


# STEP 3: Extract vendor name
vendor_match = re.search(
    r"^Shipping address[ \t]+(.+)$",
    text,
    re.MULTILINE
)


# STEP 4: Extract order and arrival dates
date_match = re.search(
    r"Order Date:\s*Expected Arrival:\s*"
    r"(\d{2}/\d{2}/\d{4})\s+"
    r"(\d{2}/\d{2}/\d{4})",
    text
)


# STEP 5: Extract total amount
total_match = re.search(
    r"^Total[ \t]+RM[ \t]+([\d,]+\.\d{2})$",
    text,
    re.MULTILINE
)


# STEP 6: Extract product lines
product_pattern = (
    r"^(.+?)[ \t]+"
    r"([\d,]+\.\d{2})[ \t]+"
    r"Units[ \t]+"
    r"([\d,]+\.\d{2})[ \t]+"
    r"(\d+(?:\.\d+)?)%[ \t]+"
    r"RM[ \t]+([\d,]+\.\d{2})$"
)

product_matches = re.findall(
    product_pattern,
    text,
    re.MULTILINE
)


# STEP 7: Validate extraction results
if not all([
    po_match,
    vendor_match,
    date_match,
    total_match,
    product_matches
]):
    raise SystemExit(
        "Required information could not be extracted. "
        "Manual review needed."
    )


# Convert dates into Odoo-friendly format
def format_date(value):
    return datetime.strptime(
        value, "%m/%d/%Y"
    ).strftime("%Y-%m-%d")


# Convert monetary text into decimal numbers
def parse_number(value):
    return Decimal(value.replace(",", ""))


# STEP 8: Prepare structured product data
products = []
subtotals = []

for match in product_matches:

    description, quantity, price, discount, amount = match

    subtotal = parse_number(amount)
    subtotals.append(subtotal)

    products.append({
        "description": description.strip(),
        "quantity": float(parse_number(quantity)),
        "unit_of_measure": "Units",
        "unit_price": float(parse_number(price)),
        "discount_percent": float(discount),
        "subtotal": float(subtotal)
    })


# STEP 9: Validate total amount
total_amount = parse_number(total_match.group(1))

if sum(subtotals) != total_amount:
    raise SystemExit(
        "Product subtotals do not match document total. "
        "Manual review needed."
    )


# STEP 10: Generate structured JSON data
payload = {
    "document_type": "purchase_order",
    "purchase_order": po_match.group(1),
    "vendor": vendor_match.group(1).strip(),
    "order_date": format_date(date_match.group(1)),
    "expected_arrival": format_date(date_match.group(2)),
    "currency": "MYR",
    "products": products,
    "total_amount": float(total_amount)
}


# STEP 11: Display extracted information
print("\n--- EXTRACTED PO DATA ---")
print(json.dumps(payload, indent=4))


# STEP 12: Save JSON file
json_path = text_path.with_suffix(".json")

json_path.write_text(
    json.dumps(payload, indent=4),
    encoding="utf-8"
)

print("\nJSON saved to:", json_path)
print("SUCCESS: PO data extraction completed!")
