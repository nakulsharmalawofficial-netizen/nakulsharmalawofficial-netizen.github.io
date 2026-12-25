"""Publishes the next approved post on each platform through the official APIs.
Instagram and LinkedIn: automatic. X: opens a GitHub issue with a one-tap link (the X API is paid).
Nothing is published until config.json holds bar_council, enrolment_no and approved_upto."""
import datetime as dt, json, os, re, sys, time, urllib.parse
import requests

H = os.path.dirname(os.path.abspath(__file__))
IG = os.getenv("IG_API", "https://graph.instagram.com")
LI = os.getenv("LI_API", "https://api.linkedin.com")
GH = os.getenv("GITHUB_API_URL", "https://api.github.com")
POLL = float(os.getenv("POLL_SECONDS", "10"))
BANNED = r"guarantee|\bbest\b|\bno\.? ?1\b|free consultation|call now|hire me|dm me|contact me|whatsapp|गारंटी|मुफ़्त सलाह|संपर्क करें|सबसे अच्छा वकील"


class Unsure(Exception):
    """The post may already be live: never retry it automatically."""


def load(n, d=None):
    p = os.path.join(H, n)
    if not os.path.exists(p): return d
    with open(p, encoding="utf-8") as f: return json.load(f)


def save_state(s):
    with open(f"{H}/posted.json", "w", encoding="utf-8") as f: json.dump(s, f, indent=1, ensure_ascii=False)


def ok(r, what):
    if r.status_code >= 300:
        raise RuntimeError(f"{what}: HTTP {r.status_code} {r.text[:300]}")
    return r


def final_post(url, what, **kw):
    """The one call that makes the post live. A lost answer means we cannot know, so do not repeat it."""
    try:
        r = requests.post(url, timeout=90, **kw)
    except requests.RequestException as e:
        raise Unsure(f"{what}: no answer ({type(e).__name__})")
    if r.status_code >= 500: raise Unsure(f"{what}: HTTP {r.status_code}")
    return ok(r, what)


def footer(cfg):
    who = f"{cfg['name']}, Advocate | {cfg['bar_council']} | Enrl. No. {cfg['enrolment_no']}"
    t = "General legal information, not legal advice. Please take independent professional advice on your facts."
    return f"\n\n{t}\n{who}" + ("\nPrepared with AI assistance and reviewed before publication." if cfg["ai_disclosure"] else "")


def media_url(cfg, post, ext):
    path = f"social/media/{post['id']}-{post['slug']}.{ext}"
    urls = [f"{cfg['site_url']}/{path}"]
    if os.getenv("GITHUB_REPOSITORY"):
        urls.append(f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{os.getenv('GITHUB_REF_NAME', 'main')}/{path}")
    size = os.path.getsize(os.path.join(os.path.dirname(H), path))
    for _ in range(18):
        for u in urls:
            try:
                r = requests.head(u, timeout=20, allow_redirects=True, headers={"Accept-Encoding": "identity"})
                if r.status_code == 200 and int(r.headers.get("Content-Length", size)) == size: return u
            except requests.RequestException: pass
        time.sleep(POLL)
    raise RuntimeError(f"{path} is not public yet")


def instagram(cfg, post):
    hd = {"Authorization": f"Bearer {os.environ['IG_TOKEN']}"}
    me = ok(requests.get(f"{IG}/me", params={"fields": "user_id"}, headers=hd, timeout=30), "Instagram login").json()
    uid = me.get("user_id") or me["data"][0]["user_id"]
    base = f"{H}/media/{post['id']}-{post['slug']}"
    body = {"caption": post["instagram"] + footer(cfg)}
    if os.path.exists(base + ".mp4"):
        body |= {"media_type": "REELS", "video_url": media_url(cfg, post, "mp4")}
    else:
        body["image_url"] = media_url(cfg, post, "jpg")
    cid = ok(requests.post(f"{IG}/{uid}/media", json=body, headers=hd, timeout=60), "Instagram upload").json()["id"]
    for _ in range(40):
        st = ok(requests.get(f"{IG}/{cid}", params={"fields": "status_code"}, headers=hd, timeout=30), "Instagram status").json()["status_code"]
        if st == "FINISHED": break
        if st in ("ERROR", "EXPIRED"): raise RuntimeError(f"Instagram could not process the file ({st})")
        time.sleep(POLL)
    else:
        raise RuntimeError("Instagram took too long to process the file")
    return final_post(f"{IG}/{uid}/media_publish", "Instagram publish", json={"creation_id": cid}, headers=hd).json()["id"]


def li_text(t):
    """LinkedIn's 'little text' format: reserved characters are escaped, hashtags use a template."""
    out = []
    for piece in re.split(r"(#\w+)", t):
        if re.fullmatch(r"#\w+", piece): out.append("{hashtag|\\#|" + piece[1:].replace("_", "\\_") + "}")
        else: out.append(re.sub(r"([\\|{}@\[\]()<>#*_~])", r"\\\1", piece))
    return "".join(out)


def linkedin(cfg, post):
    tok = os.environ["LI_TOKEN"]; auth = {"Authorization": f"Bearer {tok}"}
    me = "urn:li:person:" + ok(requests.get(f"{LI}/v2/userinfo", headers=auth, timeout=30), "LinkedIn login").json()["sub"]
    now = dt.date.today(); init = None
    for back in range(1, 9):                      # newest API version that LinkedIn accepts
        m = now.year * 12 + now.month - 1 - back
        hd = auth | {"LinkedIn-Version": f"{m // 12}{m % 12 + 1:02d}", "X-Restli-Protocol-Version": "2.0.0"}
        r = requests.post(f"{LI}/rest/images?action=initializeUpload", json={"initializeUploadRequest": {"owner": me}}, headers=hd, timeout=30)
        if r.status_code == 426: continue
        init = ok(r, "LinkedIn upload").json()["value"]; break
    if not init: raise RuntimeError("LinkedIn accepted none of the recent API versions")
    with open(f"{H}/media/{post['id']}-{post['slug']}.jpg", "rb") as f:
        ok(requests.put(init["uploadUrl"], data=f.read(), headers=auth, timeout=90), "LinkedIn image")
    body = {"author": me, "commentary": li_text(post["linkedin"] + footer(cfg)), "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "content": {"media": {"id": init["image"], "altText": post["title"]}},
            "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False}
    return final_post(f"{LI}/rest/posts", "LinkedIn publish", json=body, headers=hd).headers.get("x-restli-id", "ok")


def issue(title, body):
    repo = os.environ["GITHUB_REPOSITORY"]
    hd = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}
    return ok(requests.post(f"{GH}/repos/{repo}/issues", headers=hd, timeout=30,
              json={"title": title, "body": body, "assignees": [repo.split("/")[0]]}), "GitHub issue").json()["html_url"]


def x_text(cfg, post):
    t = f"{post['x']}\n\nGeneral info, not advice. {cfg['name']}, Adv., {cfg['bar_council']}, {cfg['enrolment_no']}"
    if len(t) > 280: raise RuntimeError(f"X text is {len(t)} characters, the limit is 280")
    return t


def x(cfg, post):
    t = x_text(cfg, post)
    return issue(f"X पोस्ट {post['id']} तैयार है: {post['title']}",
                 f"### [यहाँ दबाएँ, फिर X में Post दबाएँ](https://x.com/intent/post?text={urllib.parse.quote(t, safe='')})\n\n{t}\n\n"
                 "पोस्ट करने के बाद यह issue बंद कर दें।")


def now_ist(): return dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))


def live(cfg, p):
    """Regular posts wait for approved_upto. A news post is approved one by one and goes stale."""
    if p.get("news"):
        return p.get("approved") is True and p["expires"] >= now_ist().date().isoformat()
    return p["id"] <= cfg["approved_upto"]


def problems(cfg, posts):
    out = [f"config.json में {k} भरें" for k in ("bar_council", "enrolment_no") if not cfg[k].strip()]
    for p in posts:
        for k in ("title", "instagram", "linkedin", "x", "script"):
            m = re.search(BANNED, p[k], re.I)
            if m: out.append(f"पोस्ट {p['id']} ({k}) में BCI के हिसाब से जोखिम वाला शब्द है: {m.group(0)}")
        if p.get("news") and not (p.get("sources") and re.fullmatch(r"\d{4}-\d\d-\d\d", p.get("expires", ""))):
            out.append(f"खबर वाली पोस्ट {p['id']} में sources या expires नहीं है")
    return out


def pick(cfg, posts, done, today, regular):
    """At most one post a day on each platform. Fresh news first, then the regular series on its days."""
    if any(v["on"] == today for v in done.values()): return None
    todo = [p for p in posts if str(p["id"]) not in done]
    news = [p for p in todo if p.get("news")]
    if news: return news[-1]
    return next((p for p in todo if not p.get("news")), None) if regular else None


def main():
    cfg = load("config.json"); posts = sorted(load("posts.json"), key=lambda p: p["id"])
    posts = [p for p in posts if live(cfg, p)]; state = load("posted.json", {}); t = now_ist()
    manual = os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
    if not posts: print("Nothing approved right now."); return 0
    if not manual and not 9 <= t.hour < 22: print("Quiet hours, nothing is posted now."); return 0
    today = t.date().isoformat(); regular = manual or t.weekday() in (1, 3, 5)
    run = {"instagram": (instagram, "IG_TOKEN"), "linkedin": (linkedin, "LI_TOKEN"), "x": (x, "GITHUB_TOKEN")}
    todo = [(n, pick(cfg, posts, state.get(n, {}), today, regular)) for n in cfg["platforms"]]
    todo = [(n, p) for n, p in todo if p and os.getenv(run[n][1])]
    if not todo: print("Nothing due now, or no account is connected."); return 0
    failed = problems(cfg, [p for _, p in todo])
    if not failed:
        for name, p in todo:
            done = state.setdefault(name, {})
            try:
                done[str(p["id"])] = {"ref": run[name][0](cfg, p), "on": today}
                print(f"{name}: posted {p['id']}")
            except Unsure as e:
                done[str(p["id"])] = {"ref": "CHECK", "on": today}
                failed.append(f"{name}: {e}. पोस्ट {p['id']} शायद लग चुकी है, अकाउंट में देख लें। दोबारा नहीं डाली जाएगी।")
            except Exception as e:
                failed.append(f"{name}: {e}")
            save_state(state)
    if cfg["token_date"]:
        age = (t.date() - dt.date.fromisoformat(cfg["token_date"])).days
        if age >= 50: failed.append(f"Instagram और LinkedIn के token {age} दिन पुराने हैं। 60 दिन से पहले नए बनाकर token_date बदलें।")
    if failed:
        print("\n".join(failed))
        if state.get("_alert") != today:             # one alert a day, however often this runs
            try: issue("सोशल मीडिया प्रोग्राम: ध्यान दें", "\n\n".join(failed)); state["_alert"] = today; save_state(state)
            except Exception as e: print("Could not open an issue:", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
