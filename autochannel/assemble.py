"""Turn narration audio + scene images/clips + word timings into a finished 9:16 MP4."""
import glob
import os
import random
import subprocess

FPS = 30


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        check=True, capture_output=True, text=True).stdout
    return float(out.strip())


def scene_spans(scenes, words, total):
    """Split the narration timeline into scene spans using word counts per scene."""
    counts = [len(s["narration"].split()) for s in scenes]
    spans, i, start = [], 0, 0.0
    for n, c in enumerate(counts):
        i = min(i + c, len(words))
        if n == len(counts) - 1 or i == 0:
            end = total
        else:
            nxt = words[i][1] if i < len(words) else total
            end = (words[i - 1][2] + nxt) / 2
        spans.append((start, max(end, start + 0.5)))
        start = end
    return spans


def kenburns(img, out, dur, w, h):
    frames = max(int(dur * FPS), 1)
    zin = random.choice([True, False])
    z = "min(1+0.0009*on,1.25)" if zin else "max(1.25-0.0009*on,1)"
    run(["ffmpeg", "-y", "-loop", "1", "-i", img, "-vf",
         f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},"
         f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={FPS},"
         "format=yuv420p",
         "-t", f"{dur:.3f}", "-r", str(FPS), "-an", "-c:v", "libx264", "-preset", "veryfast", out])


def fit_clip(clip, out, dur, w, h):
    run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", clip, "-vf",
         f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},format=yuv420p",
         "-t", f"{dur:.3f}", "-an", "-c:v", "libx264", "-preset", "veryfast", out])


def ass_time(t):
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


ORANGE = "&H0030A0FF&"   # ASS colours are BGR
YELLOW = "&H0020D8FF&"
WHITE = "&H00FFFFFF&"
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")


def _clean(t):
    return t.replace("{", "").replace("}", "")


def _norm(t):
    return "".join(c for c in t.lower() if c.isalnum())


def write_captions(words, path, w, h, headline="", keywords=(), brand="", per_chunk=3,
                   style="breaking", hook_text="", hook_end=3.0):
    """Two looks:
    breaking: big yellow hook text mid-screen for the opening, then bold mixed-case captions with
              thick black outline and key words in yellow (engineering-reel look).
    jakarta:  fixed two-colour headline on top, brand tag, upper-case captions with orange key words.
    Mark headline highlight words with *stars*."""
    accent = YELLOW if style == "breaking" else ORANGE
    font = "Poppins ExtraBold" if style == "breaking" else "DejaVu Sans"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{122 if style == "breaking" else 92},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,{0 if style == "breaking" else -1},0,0,0,100,100,0,0,1,{9 if style == "breaking" else 6},3,5,50,50,0,1
Style: Head,DejaVu Sans,88,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,0,0,1,6,5,8,70,70,170,1
Style: Hook,{font},170,&H0020D8FF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,-2,0,1,12,4,5,30,30,0,1
Style: Brand,DejaVu Sans,34,&H00A0D8FF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,6,0,1,2,0,8,60,60,110,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    total_end = (words[-1][2] + 0.5) if words else 60
    lines = []
    if style == "breaking":
        hook = _clean((hook_text or headline.replace("*", "")).upper())
        if hook:
            lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(hook_end)},Hook,,0,0,0,,"
                         f"{{\\an5\\pos({w//2},{int(h*0.55)})\\q0\\fscx70\\fscy70\\t(0,120,\\fscx100\\fscy100)}}{hook}")
    else:
        if brand:
            lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(total_end)},Brand,,0,0,0,,{_clean(brand.upper())}")
        if headline:
            parts = []
            for i, seg in enumerate(_clean(headline.upper()).split("*")):
                parts.append(("{\\c" + accent + "}" if i % 2 else "{\\c" + WHITE + "}") + seg)
            lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(total_end)},Head,,0,0,0,,{{\\fad(200,0)}}" + "".join(parts))
    keys = {_norm(x) for k in keywords if k for x in k.split()}
    ypos = int(h * (0.74 if style == "breaking" else 0.70))
    for i in range(0, len(words), per_chunk):
        chunk = words[i:i + per_chunk]
        start = chunk[0][1]
        end = words[i + per_chunk][1] if i + per_chunk < len(words) else chunk[-1][2] + 0.3
        txt = []
        for word, _, _ in chunk:
            colour = accent if _norm(word) in keys else WHITE
            shown = _clean(word if style == "breaking" else word.upper())
            txt.append("{\\c" + colour + "}" + shown)
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Cap,,0,0,0,,"
                     f"{{\\an5\\pos({w//2},{ypos})\\fscx85\\fscy85\\t(0,90,\\fscx100\\fscy100)}}"
                     + " ".join(txt))
    with open(path, "w") as f:
        f.write(header + "\n".join(lines) + "\n")


def build(workdir, scenes, visuals, narration, words, out_path, w=1080, h=1920, music_dir="assets/music",
          headline="", brand="", text_style="breaking", hook_text="", whoosh=True, visual_mode="images", sfx_dir="assets/sfx",
          effects="builtin", use_music=False, music_volume=0.10):
    total = probe_duration(narration)
    spans = scene_spans(scenes, words, total)
    silent = os.path.join(workdir, "silent.mp4")
    if visual_mode == "map":
        from . import mapcam
        whoosh_at = [(max(0.0, t - (0.15 if k == "whoosh" else 0.05)), k)
                     for t, k in mapcam.render(scenes, spans, silent, visuals, w, h)]
    else:
        parts = []
        for i, ((s, e), vis) in enumerate(zip(spans, visuals)):
            part = os.path.join(workdir, f"part{i:02d}.mp4")
            if vis.endswith(".mp4"):
                fit_clip(vis, part, e - s, w, h)
            else:
                kenburns(vis, part, e - s, w, h)
            parts.append(part)
        listfile = os.path.join(workdir, "parts.txt")
        with open(listfile, "w") as f:
            f.writelines(f"file '{os.path.abspath(p)}'\n" for p in parts)
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile, "-c", "copy", silent])
        whoosh_at = [(max(0.0, st - 0.3), "whoosh") for st, _ in spans[1:]]

    subs = os.path.join(workdir, "captions.ass")
    keywords = [k for sc in scenes for k in sc.get("keywords", [])]
    hook_end = spans[0][1] if spans else 3.0
    write_captions(words, subs, w, h, headline, keywords, brand, style=text_style,
                   hook_text=hook_text, hook_end=min(max(hook_end, 2.0), 4.0))

    music = sorted(glob.glob(os.path.join(music_dir, "*.mp3"))) if use_music else []
    cmd = ["ffmpeg", "-y", "-i", silent, "-i", narration]
    mix, n_in = ["[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=1.0[v]"], ["[v]"]
    if music:
        track = random.choice(music)
        print(f"    music: {os.path.basename(track)}")
        cmd += ["-stream_loop", "-1", "-i", track]
        fade = max(0.0, total - 1.5)
        mix[0] = "[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=1.0,asplit=2[v][vkey]"
        mix.append(f"[2:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={music_volume},"
                   f"afade=t=in:d=0.4,afade=t=out:st={fade:.2f}:d=1.5[mraw]")
        # duck the music while Alan talks, let it breathe in the gaps
        mix.append("[mraw][vkey]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=350[m]")
        n_in.append("[m]")
    if effects == "elevenlabs":
        events = list(whoosh_at) + [(0.0, "hit")]
    else:  # built-in soft whoosh on camera moves only
        events = [(t, k) for t, k in whoosh_at if k == "whoosh"]
        sfx_dir = "/nonexistent"
    if whoosh and effects != "off" and events:  # whoosh on every camera move, pop on every picture, a boom on the hook
        files = {}
        for kind in ("whoosh", "pop", "hit"):
            p = os.path.join(sfx_dir, f"{kind}.mp3")
            if os.path.exists(p):
                files[kind] = p
        if "whoosh" not in files:
            wfile = os.path.join(workdir, "whoosh.wav")
            run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anoisesrc=color=pink:d=0.5:a=0.6",
                 "-af", "highpass=f=400,lowpass=f=5000,afade=t=in:d=0.3,afade=t=out:st=0.3:d=0.2",
                 "-ar", "44100", "-ac", "2", wfile])
            files["whoosh"] = wfile
        files.setdefault("pop", files["whoosh"])
        vols = {"whoosh": 0.35, "pop": 0.45, "hit": 0.5}
        for kind, path in files.items():
            times = [t for t, k in events if k == kind]
            if not times:
                continue
            idx = len([c for c in cmd if c == "-i"])
            cmd += ["-i", path]
            mix.append(f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit={len(times)}"
                       + "".join(f"[{kind}{j}]" for j in range(len(times))))
            for j, t in enumerate(times):
                ms = max(0, int(t * 1000))
                mix.append(f"[{kind}{j}]adelay={ms}|{ms},volume={vols[kind]}[{kind}d{j}]")
                n_in.append(f"[{kind}d{j}]")
    if len(n_in) > 1:
        mix.append("".join(n_in) + f"amix=inputs={len(n_in)}:duration=first:dropout_transition=0:normalize=0[a]")
    else:
        mix.append("[v]anull[a]")
    audio = ";".join(mix)
    cmd += ["-filter_complex", f"[0:v]ass={subs}:fontsdir={FONT_DIR}[vid];{audio}",
            "-map", "[vid]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", out_path]
    try:
        run(cmd)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(e.stderr.decode()[-2000:]) from e
    return out_path
