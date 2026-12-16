"""Telegram bot: sends you each video and lets you steer the channel from your phone.

Commands (send them to your bot):
  /pause            stop posting until /resume
  /resume           start posting again
  /topic <idea>     make a video about this next
  /status           last posts and queue
  /team             what each bot on the team is doing
  /reel <link>      Reel Scout watches this reel or YouTube video (or just paste/share the link)
Commands are read at the start of each scheduled run.
"""
import json
import os

import requests

STATE = "state/control.json"


def _api(method, **kw):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        return None
    r = requests.post(f"https://api.telegram.org/bot{token}/{method}", timeout=120, **kw)
    return r.json() if r.ok else None


def _chat():
    """Owner chat: from TELEGRAM_CHAT_ID, else the first person who messaged the bot (saved)."""
    if os.environ.get("TELEGRAM_CHAT_ID"):
        return os.environ["TELEGRAM_CHAT_ID"]
    if os.path.exists(STATE):
        cid = json.load(open(STATE)).get("owner_chat")
        if cid:
            return str(cid)
    return None


def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return {"paused": False, "topics": [], "offset": 0}


def save_state(st):
    os.makedirs("state", exist_ok=True)
    json.dump(st, open(STATE, "w"), indent=2)


def send(text):
    if _chat():
        _api("sendMessage", data={"chat_id": _chat(), "text": text[:4000],
                                  "disable_web_page_preview": True})


def send_video(path, caption):
    if _chat() and os.path.getsize(path) < 49_000_000:
        with open(path, "rb") as f:
            _api("sendVideo", data={"chat_id": _chat(), "caption": caption[:1000]}, files={"video": f})


def _reel_links(text):
    from . import reels
    return reels.find_links(text)


def process_commands(history):
    """Read new messages from the owner and update control state."""
    st = load_state()
    res = _api("getUpdates", data={"offset": st["offset"] + 1 if st["offset"] else 0, "timeout": 0})
    for upd in (res or {}).get("result", []):
        st["offset"] = upd["update_id"]
        msg = upd.get("message") or {}
        if not _chat() and not st.get("owner_chat") and msg.get("chat", {}).get("type") == "private":
            st["owner_chat"] = msg["chat"]["id"]   # first person to message the bot becomes the owner
            save_state(st)
            send("Connected! I'll send every video here. Commands: /pause /resume /topic <idea> /status /team")
        if str(msg.get("chat", {}).get("id")) != str(_chat()):
            continue  # ignore anyone who isn't the owner
        text = (msg.get("text") or "").strip()
        cmd, _, arg = text.partition(" ")
        cmd = cmd.lower().split("@")[0]
        if cmd == "/pause":
            st["paused"] = True
            send("Paused. Nothing will post until you send /resume.")
        elif cmd == "/resume":
            st["paused"] = False
            send("Resumed. Next video goes out at the next scheduled time.")
        elif cmd == "/topic" and arg:
            st["topics"].append(arg.strip())
            send(f"Queued topic: {arg.strip()}")
        elif cmd == "/team":
            try:
                tm = json.load(open("state/team/status.json"))
                lines = [f"{b['name']}: {b['state']}" + (f" ({b['doing']})" if b.get("doing") else "")
                         + (f"\n   last: {b['last'][:90]}" if b.get("last") else "")
                         for b in tm["bots"].values()]
                r = tm["run"]
                send(f"Team board. Last run: {r.get('title') or r.get('topic') or r['id']} ({r['state']})\n"
                     f"Health {tm.get('health', {}).get('score', '?')}/100\n\n" + "\n".join(lines))
            except Exception:
                send("No team activity yet.")
        elif cmd == "/reel" or (not cmd.startswith("/") and _reel_links(text)):
            links = _reel_links(arg if cmd == "/reel" else text)
            from . import reels
            added = [l for l in links if reels.add_to_inbox(l, source="telegram", note=text[:300])]
            send(f"Got it. Reel Scout will watch {len(added)} reel(s) on its next run." if added
                 else "Already have that one, or no reel link found.")
        elif cmd == "/status":
            last = "\n".join(f"- {h['title']}" for h in history[-5:]) or "none yet"
            send(f"{'PAUSED' if st['paused'] else 'Running'}.\nRequested topics: "
                 f"{', '.join(st['topics']) or 'none'}\nLast posts:\n{last}")
    save_state(st)
    return st
