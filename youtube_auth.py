"""Run once on your own computer to get a YouTube refresh token.

1. In Google Cloud Console, enable "YouTube Data API v3". On the OAuth consent screen pick
   "External" and press "Publish app" (In production). Left in "Testing", the token stops
   working after 7 days. Create an OAuth client of type "Desktop app" and download it as
   client_secret.json next to this file.
2. pip install google-auth-oauthlib
3. python youtube_auth.py  -> sign in with the channel's Google account.
   (Google shows "app isn't verified" for your own app: Advanced > Go to app. That's fine.)
4. Copy the three printed values into your GitHub repo secrets.
5. New Google projects upload as PRIVATE until YouTube's free API audit passes. Apply once at
   https://support.google.com/youtube/contact/yt_api_form (say it's a personal uploader for your
   own channel). Until it's approved, set publish.youtube: false in config.yaml.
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
