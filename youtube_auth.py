"""Run once on your own computer to get a YouTube refresh token.

1. In Google Cloud Console, enable "YouTube Data API v3", create an OAuth client
   of type "Desktop app", and download it as client_secret.json next to this file.
2. pip install google-auth-oauthlib
3. python youtube_auth.py  -> sign in with the channel's Google account.
4. Copy the three printed values into your GitHub repo secrets.
"""
import json
from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    "client_secret.json", scopes=["https://www.googleapis.com/auth/youtube.upload"])
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
info = json.load(open("client_secret.json"))
client = info.get("installed") or info.get("web")
print("YT_CLIENT_ID=", client["client_id"])
print("YT_CLIENT_SECRET=", client["client_secret"])
print("YT_REFRESH_TOKEN=", creds.refresh_token)
