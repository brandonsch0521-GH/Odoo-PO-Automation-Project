
import base64
from googleapiclient.discovery import build

# Reuse our existing authentication function
from test_gmail_connection import authenticate_gmail


# STEP 1: Connect to Gmail
credentials = authenticate_gmail()

service = build(
    "gmail",
    "v1",
    credentials=credentials
)


# STEP 2: Search for purchase order emails
query = "subject:P00003 has:attachment"

results = service.users().messages().list(
    userId="me",
    q=query,
    maxResults=5
).execute()

messages = results.get("messages", [])

print("Search query:", query)
print("Emails found on this page:", len(messages))

if not messages:
    print("No matching purchase order emails found.")
    exit()


# STEP 3: Read email body and attachment information
def inspect_parts(part):

    filename = part.get("filename", "")
    mime_type = part.get("mimeType", "")
    body = part.get("body", {})

    # Identify attachments
    if filename:
        print("\n--- ATTACHMENT ---")
        print("Filename:", filename)
        print("File type:", mime_type)
        print("Size:", body.get("size"), "bytes")

    # Decode plain-text email body
    elif mime_type == "text/plain" and body.get("data"):

        data = body["data"]
        data += "=" * (-len(data) % 4)

        decoded_text = base64.urlsafe_b64decode(
            data
        ).decode("utf-8", errors="replace")

        print("\n--- EMAIL BODY ---")
        print(decoded_text)

    # Inspect nested email parts
    for child in part.get("parts", []):
        inspect_parts(child)


# STEP 4: Retrieve matching emails
# this part is to read the matching emais
for item in messages:

    message = service.users().messages().get(
        userId="me",
        id=item["id"],
        format="full"
    ).execute()

    payload = message["payload"]

    headers = {
        h["name"].lower(): h["value"]
        for h in payload.get("headers", [])
    }

    print("\n============================")
    print("Message ID:", message["id"])
    print("Subject:", headers.get("subject"))
    print("From:", headers.get("from"))
    print("To:", headers.get("to"))
    print("Date:", headers.get("date"))
    print("Snippet:", message.get("snippet"))

    inspect_parts(payload)


print("\nSUCCESS: Email retrieval completed!")
