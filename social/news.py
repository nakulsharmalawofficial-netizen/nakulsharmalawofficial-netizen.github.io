"""Free news watcher: reads the public RSS feeds of newspapers and legal news sites,
keeps headlines that touch law, the Constitution, policy or India's foreign affairs, and writes news.md.
Stores only headline, source, time and link. Never copies an article."""
import datetime as dt, html, json, os, re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import requests

H = os.path.dirname(os.path.abspath(__file__))
FEEDS = {  # name: (address, headlines need a law/policy word?)
    "LiveLaw": ("https://www.livelaw.in/google_feeds.xml", False),
    "Bar and Bench": ("https://www.barandbench.com/feed", False),
    "SCC Online": ("https://www.scconline.com/blog/feed/", False),
    "The Hindu": ("https://www.thehindu.com/news/national/feeder/default.rss", True),
    "Hindustan Times": ("https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml", True),
    "Aaj Tak": ("https://www.aajtak.in/rssfeeds/?id=home", True),
    "Dainik Bhaskar": ("https://www.bhaskar.com/rss-v1--category-1061.xml", True),
    "Indian Express": ("https://indianexpress.com/section/india/feed/", True),
    "BBC World": ("https://feeds.bbci.co.uk/news/world/rss.xml", True),
}
STRONG = r"supreme court|high court|constitution|fundamental right|parliament|ordinance|\bbill\b|amendment|\bact\b|article \d+|verdict|\brules\b|सुप्रीम कोर्ट|हाई ?कोर्ट|संविधान|मौलिक अधिकार|संसद|अध्यादेश|विधेयक|संशोधन|अनुच्छेद|लोकसभा|राज्यसभा"
WORDS = STRONG + r"|\blaws?\b|legal|court|judge|judgment|policy|cabinet|ministry|minister|government|govt|scheme|notif|circular|guideline|\bRBI\b|\bSEBI\b|\bGST\b|\btax|treaty|tariff|sanction|visa|citizenship|election commission|police|\bbail\b|rights|privacy|data protection|कानून|क़ानून|अदालत|कोर्ट|फैसला|फ़ैसला|जमानत|ज़मानत|कैबिनेट|मंत्रालय|सरकार|नीति|योजना|चुनाव आयोग|नागरिकता|टैक्स|अधिसूचना|गाइडलाइन"
SKIP = r"\bhoroscope|cricket|box office|\bIPL\b|law firm|advises|deal note|is hiring|internship|moot|webinar|call for papers|राशिफल|क्रिकेट|बॉक्स ऑफिस"
SENSITIVE = r"\brape|sexual|minor girl|minor boy|suicide|\bmurder|lynch|riot|रेप|दुष्कर्म|बलात्कार|हत्या|आत्महत्या|सुसाइड|दंगा"


def local(tag): return tag.rsplit("}", 1)[-1].lower()


def when(s):
    for f in (parsedate_to_datetime, lambda v: dt.datetime.fromisoformat(v.replace("Z", "+00:00"))):
        try:
            d = f(s.strip())
            return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
        except (ValueError, TypeError): pass


def parse(raw):
    if b"<!ENTITY" in raw[:5000]: raise ValueError("feed declares entities")
    for it in ET.fromstring(raw).iter():
        if local(it.tag) not in ("item", "entry"): continue
        d = {}
        for c in it:
            v = (c.text or c.get("href") or "").strip()
            if v: d.setdefault(local(c.tag), v)
        t = when(d.get("pubdate") or d.get("published") or d.get("updated") or d.get("date") or "")
        title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", d.get("title", "")))).strip()
        if title and t and re.match(r"https?://", d.get("link", "")): yield title, d["link"].split("?")[0], t


def words(t): return {w for w in re.findall(r"[a-z]{4,}|[\u0900-\u097f]{3,}", t.lower())}


def main():
    now = dt.datetime.now(dt.timezone.utc); items, live = [], []
    for name, (url, need) in FEEDS.items():
        try:
            r = requests.get(url, timeout=25, headers={"User-Agent": "Mozilla/5.0 (compatible; personal RSS reader)"})
            r.raise_for_status(); got = list(parse(r.content))
        except Exception as e:
            print(f"{name}: not reachable ({type(e).__name__})"); continue
        live.append(name)
        for title, link, t in got:
            age = (now - t).total_seconds() / 3600
            if not -1 <= age <= 36 or re.search(SKIP, title, re.I): continue
            if need and not re.search(WORDS, title, re.I): continue
            score = 2 * len(set(m.lower() for m in re.findall(STRONG, title, re.I))) + (0 if need else 1) - age / 18
            items.append(dict(title=title, link=link, source=name, time=t.isoformat(), score=round(score, 2),
                              sensitive=bool(re.search(SENSITIVE, title, re.I))))
    if not live: raise SystemExit("No news source answered; the old list is kept")
    items.sort(key=lambda i: -i["score"]); top = []
    for i in items:                                 # the same story in two papers counts once, and ranks higher
        same = next((k for k in top if len(words(i["title"]) & words(k["title"])) >= .5 * min(len(words(i["title"])), len(words(k["title"]))) > 0), None)
        if same:
            if i["source"] not in same["also"] + [same["source"]]: same["also"].append(i["source"]); same["score"] += 1.5
        else: top.append(i | {"also": []})
    top = sorted(top, key=lambda i: -i["score"])[:30]
    with open(f"{H}/news.json", "w", encoding="utf-8") as f: json.dump(top, f, ensure_ascii=False, indent=1)
    ist = now.astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    out = [f"# News watch, {ist:%d %b %Y, %I:%M %p} IST\n", f"Sources that answered: {', '.join(live)}\n"]
    for n, i in enumerate(top, 1):
        out.append(f"{n}. [{i['title'].replace('[', '(').replace(']', ')')}]({i['link']}) · {', '.join([i['source']] + i['also'])}" + (" · ⚠️ sensitive" if i["sensitive"] else ""))
    with open(f"{H}/news.md", "w", encoding="utf-8") as f: f.write("\n".join(out) + "\n")
    print(len(top), "headlines from", len(live), "sources")


if __name__ == "__main__":
    main()
