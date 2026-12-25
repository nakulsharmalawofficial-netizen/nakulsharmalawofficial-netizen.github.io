"""Makes the picture card and the vertical video for each post. Free: Pillow + ffmpeg only.
Card : media/<id>-<slug>.jpg  (always)
Video: media/<id>-<slug>.mp4  (when voice/<id>.<ext> exists: your own recording)
Photo: photo.jpg (optional) is shown in the video as it is; it is never altered or animated."""
import glob, hashlib, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageOps, features

H = os.path.dirname(os.path.abspath(__file__))
BG, INK, MUTED, ACC, BRASS, LINE = "#fbfaf7", "#1c2230", "#5d6576", "#1f3a5f", "#9a7b3f", "#e4e1d8"
AUDIO = ("m4a", "mp3", "wav", "ogg", "opus", "aac")


def load(n):
    with open(os.path.join(H, n), encoding="utf-8") as f:
        return json.load(f)


def font(size, bold=True):
    return ImageFont.truetype(f"{H}/fonts/Mukta-{'Bold' if bold else 'Regular'}.ttf", size,
                              layout_engine=ImageFont.Layout.RAQM)


def wrap(d, text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = f"{cur} {w}".strip()
        if cur and d.textlength(t, font=f) > width:
            lines.append(cur); cur = w
        else:
            cur = t
    return lines + [cur]


def block(d, x, y, text, f, fill, width, gap):
    for ln in wrap(d, text, f, width):
        d.text((x, y), ln, font=f, fill=fill); y += gap
    return y


def identity(cfg):
    s = f"{cfg['name']}, Advocate"
    if cfg["bar_council"]:
        s += f" · {cfg['bar_council']}"
    return s + (f" · Enrl. No. {cfg['enrolment_no']}" if cfg["enrolment_no"] else "")


def frame(post, cfg, size, shown=99, photo=None):
    """Largest text size that fits every point, the same on each still of a video."""
    for k in (1, .94, .88, .82, .76, .7):
        try:
            draw(post, cfg, size, 99, photo, k)
            return draw(post, cfg, size, shown, photo, k)
        except OverflowError:
            pass
    raise SystemExit(f"Post {post['id']}: text does not fit, shorten the title or points")


def draw(post, cfg, size, shown, photo, k):
    """One still. `shown` = how many points are visible (the video reveals them one by one)."""
    W, Ht = size
    tall = Ht > 1500
    im = Image.new("RGB", size, BG); d = ImageDraw.Draw(im)
    x, width = 84, W - 168
    y = 230 if tall else 84
    if photo:
        r = 230
        mask = Image.new("L", (r * 4, r * 4), 0); ImageDraw.Draw(mask).ellipse((0, 0, r * 4, r * 4), fill=255)
        im.paste(ImageOps.fit(photo, (r, r), centering=(.5, .35)), (x, y), mask.resize((r, r)))
        d.text((x + r + 36, y + 62), cfg["name"], font=font(48), fill=INK)
        d.text((x + r + 36, y + 122), "Advocate", font=font(38, False), fill=MUTED)
        y += r + 70
    y = block(d, x, y, post["title"], font(int(88 * k)), ACC, width, int(112 * k)) + 50
    for i, p in enumerate(post["points"]):
        if i >= shown:
            break
        d.text((x, y - 8), "12345"[i], font=font(72), fill=BRASS)
        y = max(block(d, x + 84, y, p, font(int(58 * k)), INK, width - 84, int(78 * k)), y + 84) + int(44 * k)
    by = Ht - (400 if tall else 236)
    if y > by - 10:
        raise OverflowError
    d.line((x, by, W - x, by), fill=LINE, width=3)
    d.text((x, by + 22), post["law"], font=font(36), fill=BRASS)
    d.text((x, by + 74), "General legal information, not legal advice", font=font(32, False), fill=MUTED)
    s = 32
    while d.textlength(identity(cfg), font=font(s, False)) > width:
        s -= 1
    d.text((x, by + 120), identity(cfg), font=font(s, False), fill=MUTED)
    return im


def voice_for(pid):
    return next((f for e in AUDIO for f in glob.glob(f"{H}/voice/{pid}.{e}")), None)


def seconds(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def video(post, cfg, voice, out):
    dur = seconds(voice) + .6
    if not 3 <= dur <= 180:
        raise SystemExit(f"Voice {post['id']}: keep the recording between 3 seconds and 3 minutes")
    photo = None
    if os.path.exists(f"{H}/photo.jpg"):
        photo = ImageOps.exif_transpose(Image.open(f"{H}/photo.jpg")).convert("RGB")
    n = len(post["points"]); fade = .4
    w = [len(post["title"])] + [len(p) for p in post["points"]]
    part = [dur * v / sum(w) for v in w]
    with tempfile.TemporaryDirectory() as t:
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for i in range(n + 1):
            frame(post, cfg, (1080, 1920), i, photo).save(f"{t}/{i}.png")
            cmd += ["-loop", "1", "-framerate", "30", "-t", f"{part[i] + (fade if i < n else 0):.3f}", "-i", f"{t}/{i}.png"]
        cmd += ["-i", voice]
        fc, prev, at = [], "0:v", 0
        for i in range(1, n + 1):
            at += part[i - 1]
            fc.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={fade}:offset={at:.3f}[v{i}]"); prev = f"v{i}"
        fc.append(f"color=c=0x9a7b3f:s=1080x12:r=30:d={dur:.3f}[bar]")
        fc.append(f"[{prev}][bar]overlay=x='-W+W*t/{dur:.3f}':y=0:shortest=1,format=yuv420p[v]")
        fc.append(f"[{n + 1}:a]loudnorm=I=-16:TP=-1.5,aresample=48000,apad[a]")
        subprocess.run(cmd + ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
                              "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "128k",
                              "-movflags", "+faststart", out], check=True)


def main():
    if not features.check("raqm"):
        raise SystemExit("Hindi text shaping (libraqm) is missing")
    cfg = load("config.json"); os.makedirs(f"{H}/media", exist_ok=True)
    stamp_file = f"{H}/media/.made.json"
    made = json.load(open(stamp_file)) if os.path.exists(stamp_file) else {}
    for p in load("posts.json"):
        base = f"{H}/media/{p['id']}-{p['slug']}"; v = voice_for(p["id"])
        h = hashlib.sha256(json.dumps([p["title"], p["points"], p["law"], identity(cfg)]).encode())
        with open(__file__, "rb") as f: h.update(f.read())
        card = h.hexdigest()
        if made.get(f"{p['id']}c") != card or not os.path.exists(base + ".jpg"):
            frame(p, cfg, (1080, 1350)).save(base + ".jpg", quality=92); made[f"{p['id']}c"] = card
            print("card", p["id"])
        if v:
            for f in (v, f"{H}/photo.jpg"):
                if os.path.exists(f):
                    with open(f, "rb") as fh: h.update(fh.read())
            if made.get(f"{p['id']}v") != h.hexdigest() or not os.path.exists(base + ".mp4"):
                video(p, cfg, v, base + ".mp4"); made[f"{p['id']}v"] = h.hexdigest(); print("video", p["id"])
    json.dump(made, open(stamp_file, "w"), indent=1)


if __name__ == "__main__":
    main()
