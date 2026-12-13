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
WHITE = "&H00FFFFFF&"


def _clean(t):
    return t.replace("{", "").replace("}", "")


def _norm(t):
    return "".join(c for c in t.lower() if c.isalnum())


def write_captions(words, path, w, h, headline="", keywords=(), brand="", per_chunk=3):
    """Jakarta-style overlay: fixed two-colour headline on top, brand tag, and big captions
    where key words light up orange. Mark headline highlight words with *stars*."""
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,0,0,1,6,4,5,60,60,0,1
Style: Head,DejaVu Sans,88,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,0,0,1,6,5,8,70,70,170,1
Style: Brand,DejaVu Sans,34,&H00A0D8FF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,6,0,1,2,0,8,60,60,110,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    total_end = (words[-1][2] + 0.5) if words else 60
    lines = []
    if brand:
        lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(total_end)},Brand,,0,0,0,,{_clean(brand.upper())}")
    if headline:
        parts = []
        for i, seg in enumerate(_clean(headline.upper()).split("*")):
            parts.append(("{\\c" + ORANGE + "}" if i % 2 else "{\\c" + WHITE + "}") + seg)
        lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(total_end)},Head,,0,0,0,,{{\\fad(200,0)}}" + "".join(parts))
    keys = {_norm(k) for k in keywords if k}
    for i in range(0, len(words), per_chunk):
        chunk = words[i:i + per_chunk]
        start = chunk[0][1]
        end = words[i + per_chunk][1] if i + per_chunk < len(words) else chunk[-1][2] + 0.3
        txt = []
        for word, _, _ in chunk:
            colour = ORANGE if _norm(word) in keys else WHITE
            txt.append("{\\c" + colour + "}" + _clean(word.upper()))
        # quick pop-in for each caption chunk
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Cap,,0,0,0,,"
                     f"{{\\an5\\pos({w//2},{int(h*0.70)})\\fscx85\\fscy85\\t(0,90,\\fscx100\\fscy100)}}"
                     + " ".join(txt))
    with open(path, "w") as f:
        f.write(header + "\n".join(lines) + "\n")


def build(workdir, scenes, visuals, narration, words, out_path, w=1080, h=1920, music_dir="assets/music",
          headline="", brand=""):
    total = probe_duration(narration)
    spans = scene_spans(scenes, words, total)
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
    silent = os.path.join(workdir, "silent.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile, "-c", "copy", silent])

    subs = os.path.join(workdir, "captions.ass")
    keywords = [k for sc in scenes for k in sc.get("keywords", [])]
    write_captions(words, subs, w, h, headline, keywords, brand)

    music = sorted(glob.glob(os.path.join(music_dir, "*.mp3")))
    cmd = ["ffmpeg", "-y", "-i", silent, "-i", narration]
    if music:
        cmd += ["-stream_loop", "-1", "-i", random.choice(music)]
        audio = ("[1:a]volume=1.0[v];[2:a]volume=0.12[m];"
                 "[v][m]amix=inputs=2:duration=first:dropout_transition=0[a]")
    else:
        audio = "[1:a]anull[a]"
    cmd += ["-filter_complex", f"[0:v]ass={subs}[vid];{audio}",
            "-map", "[vid]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", out_path]
    try:
        run(cmd)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(e.stderr.decode()[-2000:]) from e
    return out_path
