
import os
import json

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


# STEP 1: Define Gmail access permissions
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly"
]


# STEP 2: Authenticate with Google
def authenticate_gmail():
    creds = None

    # Check for existing authorization token
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file(
            "token.json",
            SCOPES
        )

    # Authenticate if no valid credentials exist
    if not creds or not creds.valid:

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json",
                SCOPES
            )

            creds = flow.run_local_server(port=0)

        # Save authorization token for future use
        with open("token.json", "w") as token:
            token.write(creds.to_json())

    return creds


# STEP 3: Obtain authenticated credentials
credentials = authenticate_gmail()


# STEP 4: Establish Gmail API connection
service = build(
    "gmail",
    "v1",
    credentials=credentials
)


# STEP 5: Retrieve Gmail profile
profile = service.users().getProfile(
    userId="me"
).execute()


# STEP 6: Display API response
print("\n--- GMAIL PROFILE ---")
print(json.dumps(profile, indent=4))

print("\nSUCCESS: Gmail API connection established!")
