"""Run once to get the three Instagram secrets for free direct posting (no Upload-Post).

Before you run it (about 10 minutes, all free):
 1. Instagram app: Settings > Account type > switch to Professional (Creator or Business).
 2. Link that Instagram account to a Facebook Page you manage (Instagram: Accounts Center,
    or the Page's Settings > Linked accounts). A new empty Page is fine.
 3. developers.facebook.com > My Apps > Create app > use case "Other" > type "Business".
    In the app, add the product "Instagram" and pick "API setup with Facebook login".
    App settings > Basic: copy the App ID and App secret.
 4. developers.facebook.com/tools/explorer: pick your app, "Get User Access Token", tick
    instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement,
    pages_manage_posts, business_management. Generate, allow, copy the token.
    The app can stay in Development mode: it only posts to your own account.

Then:  python tools/instagram_auth.py APP_ID APP_SECRET SHORT_TOKEN
and paste the three printed lines into GitHub > repo Settings > Secrets and variables > Actions.
"""
import sys

import requests

G = "https://graph.facebook.com/v25.0"


def get(path, **params):
    r = requests.get(f"{G}/{path}", params=params, timeout=60)
    js = r.json()
    if "error" in js:
        sys.exit(f"Facebook said: {js['error'].get('message')}")
    return js


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    app_id, secret, short = sys.argv[1:]
    # A long-lived user token makes Page tokens that never expire.
    long_user = get("oauth/access_token", grant_type="fb_exchange_token", client_id=app_id,
                    client_secret=secret, fb_exchange_token=short)["access_token"]
    pages = get("me/accounts", access_token=long_user, fields="id,name,access_token,instagram_business_account{id,username}")
    found = [p for p in pages.get("data", []) if p.get("instagram_business_account")]
    if not found:
        names = ", ".join(p["name"] for p in pages.get("data", [])) or "none"
        sys.exit(f"No Page with a linked Instagram professional account (Pages seen: {names}). Do steps 1-2.")
    for p in found:
        ig = p["instagram_business_account"]
        print(f"\n# Page '{p['name']}' -> Instagram @{ig.get('username')}")
        print(f"IG_USER_ID={ig['id']}")
        print(f"IG_PAGE_ID={p['id']}")
        print(f"IG_ACCESS_TOKEN={p['access_token']}")
    if len(found) > 1:
        print("\nMore than one account found: use the block for the What If Lab account.")


if __name__ == "__main__":
    main()
