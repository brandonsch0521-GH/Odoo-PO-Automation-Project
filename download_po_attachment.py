
import base64
from pathlib import Path
from googleapiclient.discovery import build

from test_gmail_connection import authenticate_gmail


# STEP 1: Connect to Gmail
credentials = authenticate_gmail()

service = build(
    "gmail",
    "v1",
    credentials=credentials
)


# STEP 2: Create a local downloads folder
download_folder = Path("downloads")
download_folder.mkdir(exist_ok=True)


# STEP 3: Search for the purchase order email
po_number = "P00003"

query = f"subject:{po_number} has:attachment filename:pdf"

results = service.users().messages().list(
    userId="me",
    q=query,
    maxResults=5
).execute()

messages = results.get("messages", [])

print("Search query:", query)
print("Emails found on this page:", len(messages))

if not messages:
    print("No matching emails found.")
    exit()


# STEP 4: Define the attachment download function
def download_attachments(part, message_id):

    filename = part.get("filename", "")
    mime_type = part.get("mimeType", "")
    body = part.get("body", {})

    downloaded = 0

    # Only download PDF attachments
    if filename and mime_type == "application/pdf":

        print("\n--- PDF ATTACHMENT FOUND ---")
        print("Filename:", filename)

        attachment_id = body.get("attachmentId")

        # Retrieve attachment data
        if attachment_id:

            attachment = (
                service.users().messages().attachments().get(
                    userId="me",
                    messageId=message_id,
                    id=attachment_id
                ).execute()
            )

            data = attachment.get("data")

        else:
            data = body.get("data")

        if data:

            # Decode Base64URL into actual file bytes
            data += "=" * (-len(data) % 4)
            file_data = base64.urlsafe_b64decode(data)

            # Use a fixed local filename based on the PO
            file_path = (
                download_folder /
                f"Purchase Order - {po_number}.pdf"
            )

            if not file_data.startswith(b"%PDF-"):
                print("Invalid PDF data. Skipping.")

            elif file_path.exists():
                print("File already exists. Skipping:", file_path)

            else:
                file_path.write_bytes(file_data)

                print("Downloaded:", file_path)
                print("File size:", len(file_data), "bytes")

                downloaded += 1

    # Inspect nested message parts
    for child in part.get("parts", []):
        downloaded += download_attachments(
            child,
            message_id
        )

    return downloaded


# STEP 5: Retrieve emails and download attachments
total_downloaded = 0

for item in messages:

    message = service.users().messages().get(
        userId="me",
        id=item["id"],
        format="full"
    ).execute()

    total_downloaded += download_attachments(
        message["payload"],
        message["id"]
    )


# STEP 6: Display final result
print("\n--- DOWNLOAD SUMMARY ---")
print("New PDF files downloaded:", total_downloaded)

if total_downloaded > 0:
    print("SUCCESS: PDF download completed!")
else:
    print("No new PDF files downloaded.")
