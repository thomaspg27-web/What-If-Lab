"""Post the next Gerald skit: render it, then Instagram + TikTok (uncut) and YouTube (bleeped).

python -m gerald.post [--skit queue/gerald/020-x.json] [--no-post]

Order: state/gerald.json "priority" (skit numbers, e.g. time-sensitive Christmas ones) first, then the
lowest number in queue/gerald/. Skits without "actors" (the old Brenda/cop ones) are never picked. "paused": true stops posting. Posted skits move to queue/gerald/done/
and are logged in state/gerald-posted.json (with the post links once Upload-Post reports them).
"""
import glob
import json
import os
import shutil
import sys

import requests

from . import make

STATE = 'state/gerald.json'
LOG = 'state/gerald-posted.json'
API = 'https://api.upload-post.com/api'


def _h():
    return {"Authorization": f"Apikey {os.environ['UPLOADPOST_API_KEY']}"}


def uploadpost(path, title, caption, description, tags, platforms):
    tags = [t.lstrip('#') for t in tags]
    hashtags = ' '.join(f'#{t}' for t in tags)
    data = [("user", os.environ["UPLOADPOST_USER"]), ("title", f"{caption}\n\n{hashtags}"[:2200]),
            ("youtube_title", title[:100]), ("description", f"{description}\n\n{hashtags}"),
            ("privacyStatus", "public"), ("privacy_level", "PUBLIC_TO_EVERYONE"),
            ("containsSyntheticMedia", "true"), ("is_aigc", "true"),
            ("media_type", "REELS"), ("async_upload", "true")]
    data += [("platform[]", p) for p in platforms] + [("tags[]", t) for t in tags]
    key = os.path.basename(os.path.dirname(os.path.dirname(path))) + '-' + os.path.basename(os.path.dirname(path))
    with open(path, 'rb') as f:
        r = requests.post(f"{API}/upload", timeout=900, headers={**_h(), "Idempotency-Key": key},
                          data=data, files={"video": ("video.mp4", f, "video/mp4")})
    js = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"text": r.text}
    if not r.ok or js.get("success") is False:
        raise RuntimeError(f"Upload-Post failed ({r.status_code}): {js}")
    return js.get('request_id') or js.get('job_id') or str(js)[:200]


def status(request_id):
    r = requests.get(f"{API}/uploadposts/status", params={"request_id": request_id}, timeout=60, headers=_h())
    try:
        js = r.json()
    except ValueError:
        return {}
    out = {}
    for res in js.get('results', []):
        out[res.get('platform')] = res.get('post_url') or ('error: ' + str(res.get('error'))[:120] if res.get('success') is False else 'pending')
    print(f"STATUS {request_id}: {js.get('status')} {out}")
    return out


def refresh_links(log, extra=()):
    """fill in post links for recent posts (Upload-Post posts asynchronously)"""
    for e in log[-6:]:
        for rid in e.get('requests', []):
            links = status(rid)
            for p, u in links.items():
                if u.startswith('http') or not e.get('links', {}).get(p, '').startswith('http'):
                    e.setdefault('links', {})[p] = u
    for rid in extra:
        status(rid)


def pick(st):
    queue = [q for q in sorted(glob.glob('queue/gerald/[0-9]*.json')) if json.load(open(q)).get('actors')]
    for n in st.get('priority', []):
        hit = [q for q in queue if os.path.basename(q).startswith(f'{n}-')]
        if hit:
            return hit[0]
    return queue[0] if queue else None


def main():
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    log = json.load(open(LOG)) if os.path.exists(LOG) else []
    no_post = '--no-post' in sys.argv
    if os.environ.get('UPLOADPOST_API_KEY'):
        refresh_links(log, st.get('check_status', []))
    skit_path = sys.argv[sys.argv.index('--skit') + 1] if '--skit' in sys.argv else None
    if not skit_path:
        if st.get('paused'):
            print('Gerald posting is paused (state/gerald.json).')
            json.dump(log, open(LOG, 'w'), indent=1)
            return
        skit_path = pick(st)
    if not skit_path:
        print('No Gerald skits left in queue/gerald/.')
        json.dump(log, open(LOG, 'w'), indent=1)
        return
    slug = os.path.splitext(os.path.basename(skit_path))[0]
    out = f'out/{slug}'
    print(f'Making {slug}')
    skit = make.make(skit_path, out)
    if no_post:
        print(f'Test only: videos in {out}/ig and {out}/yt')
        return
    desc = skit['description'] + '\n\nMusic: "Sneaky Snitch" Kevin MacLeod (incompetech.com), CC BY 4.0'
    tags = skit.get('hashtags', ['goose', 'funny', 'animation', 'comedy'])[:5]
    reqs = [uploadpost(f'{out}/ig/video.mp4', skit['title'], desc, desc, tags, ['instagram', 'tiktok'])]
    yt_tags = [t for t in tags if t != 'shorts'][:4] + ['shorts']
    reqs.append(uploadpost(f'{out}/yt/video.mp4', skit.get('title_youtube') or skit['title'], desc, desc, yt_tags, ['youtube']))
    print(f'Posted {slug}: {reqs}')
    os.makedirs('queue/gerald/done', exist_ok=True)
    shutil.move(skit_path, f'queue/gerald/done/{os.path.basename(skit_path)}')
    if st.get('priority'):
        st['priority'] = [n for n in st['priority'] if not os.path.basename(skit_path).startswith(f'{n}-')]
    st.pop('check_status', None)
    log.append({'skit': slug, 'title': skit['title'], 'requests': reqs})
    json.dump(st, open(STATE, 'w'), indent=1)
    json.dump(log, open(LOG, 'w'), indent=1)


if __name__ == '__main__':
    main()
