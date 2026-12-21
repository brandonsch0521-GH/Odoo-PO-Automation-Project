
import requests
import json
from getpass import getpass

# Step 1: Connection details
url = "https://edu-testing-brandon.odoo.com"
api_key = getpass("Enter your Odoo API key: ")

# Step 2: Authentication headers (To tell the API who you are, when trying to access Odoo)
headers = {
    "Authorization": f"bearer {api_key}",
    "Content-Type": "application/json",
}

# Step 3: API endpoint (which model and method to access?)
endpoint = f"{url}/json/2/purchase.order/search_read"

# Step 4: Request payload (example of payload information)
payload = {
    "domain": [
        ["name", "=", "P00003"],
        ["company_id.name", "=", 
         "PrintCraft Sdn Bhd (V2 Practice)"]
    ],
    "fields": [
        "name",
        "partner_id",
        "amount_total",
        "state"
    ],
    "limit": 1
}

# Step 5: Send API request
response = requests.post(
    endpoint,
    headers=headers,
    json=payload,
    timeout=30
)

# Step 6: Display API response
print("Status code:", response.status_code)

if response.ok:
    print(json.dumps(response.json(), indent=4))
else:
    print(response.text)
