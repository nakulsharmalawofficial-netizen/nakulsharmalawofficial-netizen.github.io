"""Static website generator.

Reads config/brand.yaml, site_builder/pages/*.md and content/approved/*.md and
writes a complete, SEO-ready site to site_builder/dist/ (deploy that folder to
Netlify, Cloudflare Pages or GitHub Pages — all free).

Also generates: share images (Open Graph) for every guide, favicons, sitemap.xml
with lastmod dates, robots.txt, llms.txt, an RSS feed and a 404 page.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import textwrap
from datetime import date, datetime
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape

from agents.common import APPROVED, brand, read_md

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"
FONTS = HERE / "fonts"
MD_EXT = ["extra", "toc", "sane_lists", "smarty"]
MD_CFG = {"toc": {"toc_depth": "2"}}


# ── Markdown ──────────────────────────────────────────────────────────────────
def md_to_html(text: str) -> str:
    return markdown.markdown(text, extensions=MD_EXT, extension_configs=MD_CFG)


def md_with_toc(text: str) -> tuple[str, str]:
    md = markdown.Markdown(extensions=MD_EXT, extension_configs=MD_CFG)
    html = md.convert(text)
    toc = md.toc if md.toc_tokens and len(md.toc_tokens) >= 3 else ""
    return html, toc


def human_date(iso: str) -> str:
    try:
        d = datetime.strptime(str(iso)[:10], "%Y-%m-%d")
    except ValueError:
        return str(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


# ── Content ───────────────────────────────────────────────────────────────────
def load_articles() -> list[dict]:
    arts = []
    for p in APPROVED.glob("*.md"):
        meta, body = read_md(p)
        meta["html"], meta["toc"] = md_with_toc(body)
        meta["url"] = f"/insights/{meta['slug']}/"
        meta["words"] = len(body.split())
        meta["date"] = str(meta.get("date", ""))
        meta["updated"] = str(meta.get("updated") or "")
        meta["date_human"] = human_date(meta["date"])
        meta["updated_human"] = human_date(meta["updated"]) if meta["updated"] else ""
        meta["og_image"] = f"/static/og/{meta['slug']}.png"
        arts.append(meta)
    return sorted(arts, key=lambda a: (a["date"], a["updated"]), reverse=True)


# ── Structured data (schema.org) ──────────────────────────────────────────────
def person_id(b: dict) -> str:
    return b["site_url"].rstrip("/") + "/#person"


def person_schema(b: dict) -> dict:
    base = b["site_url"].rstrip("/")
    same_as = [v for v in b.get("social", {}).values() if v]
    out = {
        "@context": "https://schema.org",
        "@type": "Person",
        "@id": person_id(b),
        "name": b["name"],
        "jobTitle": b["title"],
        "url": base + "/about/",
        "image": base + "/static/og/default.png",
        "knowsAbout": [a["name"] for a in b["practice_areas"]],
        "knowsLanguage": b.get("languages_spoken", ["English"]),
        "areaServed": {"@type": "City", "name": b["primary_city"]},
        "address": {"@type": "PostalAddress", "addressLocality": b["primary_city"], "addressCountry": "IN"},
        "sameAs": same_as,
    }
    if b["contact"].get("email"):
        out["email"] = "mailto:" + b["contact"]["email"]
    return out


def website_schema(b: dict) -> dict:
    base = b["site_url"].rstrip("/")
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "@id": base + "/#website",
        "name": f"{b['name']}, {b['title']}",
        "url": base + "/",
        "inLanguage": "en-IN",
        "description": b.get("home_description") or b["tagline"],
        "publisher": {"@id": person_id(b)},
    }


def breadcrumbs(b: dict, trail: list[tuple[str, str]]) -> dict:
    base = b["site_url"].rstrip("/")
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": base + path}
            for i, (name, path) in enumerate(trail)
        ],
    }


def article_schema(b: dict, a: dict) -> list[dict]:
    base = b["site_url"].rstrip("/")
    url = base + a["url"]
    author = {"@type": "Person", "@id": person_id(b), "name": b["name"], "jobTitle": b["title"], "url": base + "/about/"}
    out = [{
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": a["title"][:110],
        "description": a.get("description", ""),
        "image": [base + a["og_image"]],
        "datePublished": a["date"],
        "dateModified": a["updated"] or a["date"],
        "author": author,
        "publisher": author,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "articleSection": a.get("area_name", ""),
        "keywords": ", ".join(a.get("keywords", [])),
        "inLanguage": "en-IN",
        "isAccessibleForFree": True,
    }]
    if a.get("faqs"):
        out.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f["question"],
                 "acceptedAnswer": {"@type": "Answer", "text": f["answer"]}}
                for f in a["faqs"]
            ],
        })
    out.append(breadcrumbs(b, [("Home", "/"), ("Guides", "/insights/"),
                               (a.get("area_name") or "Guide", f"/practice/{a.get('practice_area')}/"),
                               (a["title"], a["url"])]))
    return out


# ── Images: share cards and favicons ──────────────────────────────────────────
NAVY, INK, BRASS, MUTED = (18, 27, 43), (240, 237, 230), (207, 174, 109), (170, 177, 190)


def _font(name: str, size: int):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(str(FONTS / name), size)
    except OSError:
        return ImageFont.load_default()


def _wrap(draw, text: str, font, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def og_card(path: Path, b: dict, kicker: str, title: str, foot: str) -> None:
    """1200×630 share image: dark navy card, brass rule, serif title."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    W, H, M = 1200, 630, 80
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 14, H], fill=BRASS)
    d.text((M, 70), kicker.upper(), font=_font("Inter_600SemiBold.ttf", 26), fill=BRASS)
    size = 66
    while size > 40:
        f = _font("SourceSerif4_600SemiBold.ttf", size)
        lines = _wrap(d, title, f, W - 2 * M)
        if len(lines) <= 4:
            break
        size -= 4
    y = 135
    for line in lines[:5]:
        d.text((M, y), line, font=f, fill=INK)
        y += int(size * 1.22)
    d.line([(M, H - 120), (W - M, H - 120)], fill=(60, 70, 88), width=2)
    d.text((M, H - 98), f"{b['name']}, {b['title']} · {b['primary_city']}", font=_font("Inter_600SemiBold.ttf", 28), fill=INK)
    d.text((M, H - 58), foot, font=_font("Inter_500Medium.ttf", 22), fill=MUTED)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)


def favicons(static: Path) -> None:
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
           '<rect width="64" height="64" rx="12" fill="#1f3a5f"/>'
           '<text x="32" y="43" text-anchor="middle" font-family="Georgia,serif" font-size="30" '
           'font-weight="700" fill="#f0ede6">NS</text>'
           '<rect x="14" y="50" width="36" height="3" fill="#cfae6d"/></svg>')
    (static / "favicon.svg").write_text(svg, encoding="utf-8")
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    for size, name in ((32, "favicon-32.png"), (180, "apple-touch-icon.png"), (512, "icon-512.png")):
        s = 4  # supersample for smooth edges
        img = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        r = int(size * s * 0.19)
        d.rounded_rectangle([0, 0, size * s - 1, size * s - 1], radius=r, fill=(31, 58, 95, 255))
        f = _font("SourceSerif4_600SemiBold.ttf", int(size * s * 0.48))
        tw = d.textlength("NS", font=f)
        d.text(((size * s - tw) / 2, size * s * 0.17), "NS", font=f, fill=(240, 237, 230, 255))
        d.rectangle([size * s * 0.22, size * s * 0.78, size * s * 0.78, size * s * 0.82], fill=(207, 174, 109, 255))
        img.resize((size, size), Image.LANCZOS).save(static / name, "PNG", optimize=True)


# ── Build ─────────────────────────────────────────────────────────────────────
def main() -> None:
    b = brand()
    base = b["site_url"].rstrip("/")
    host = base.split("://", 1)[-1]
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(HERE / "static", DIST / "static")
    favicons(DIST / "static")

    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape())
    env.filters["tojson_ld"] = lambda d: json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    articles = load_articles()
    areas = {a["slug"]: a for a in b["practice_areas"]}
    for a in articles:
        a["area_name"] = areas.get(a.get("practice_area"), {}).get("name", "")

    x_url = (b.get("social") or {}).get("x") or ""
    css = (HERE / "static" / "style.css").read_bytes()
    common = dict(b=b, year=date.today().year, areas=b["practice_areas"],
                  x_handle=x_url.rstrip("/").rsplit("/", 1)[-1] if x_url else "",
                  asset_v=hashlib.sha1(css).hexdigest()[:8])
    urls: list[tuple[str, str]] = []   # (path, lastmod)

    def render(path: str, template: str, lastmod: str = "", out_file: str = "", **ctx) -> None:
        if out_file:
            out = DIST / out_file
        else:
            out = DIST / path.strip("/") / "index.html" if path != "/" else DIST / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(env.get_template(template).render(**common, path=path, **ctx), encoding="utf-8")
        if not out_file:
            urls.append((path, lastmod))

    newest = max([a["updated"] or a["date"] for a in articles], default="")

    # Share images
    og_card(DIST / "static" / "og" / "default.png", b, f"{b['title']} · {b['primary_city']}",
            "Plain-English guides on law and procedure in Delhi’s courts and tribunals", host)
    for a in articles:
        og_card(DIST / a["og_image"].lstrip("/"), b, f"Legal guide · {a['area_name']}", a["title"], host)

    render("/", "index.html", lastmod=newest, articles=articles[:6],
           schema=[person_schema(b), website_schema(b)],
           title=f"{b['name']}, {b['title']} in {b['primary_city']} | Legal Guides",
           description=b.get("home_description") or b["tagline"])

    for page in sorted((HERE / "pages").glob("*.md")):
        meta, body = read_md(page)
        body = re.sub(r"<!--.*?-->", "", body, flags=re.S)  # drop TODO notes
        path = f"/{page.stem}/"
        schema = [breadcrumbs(b, [("Home", "/"), (meta.get("title", page.stem.title()), path)])]
        if page.stem == "about":
            schema.insert(0, person_schema(b))
        render(path, "page.html", page=meta, html=md_to_html(body.format(**flat(b))),
               articles=articles,
               schema=schema,
               title=(meta.get("seo_title") or meta.get("title", page.stem.title())).format(**flat(b)),
               description=meta.get("description", "").format(**flat(b)))

    used = {a.get("practice_area") for a in articles}
    render("/insights/", "insights.html", lastmod=newest, articles=articles, used_areas=used,
           schema=[breadcrumbs(b, [("Home", "/"), ("Guides", "/insights/")])],
           title=f"Legal Guides for Delhi: Bail, Cheque Bounce, SARFAESI, Consumer | {b['name']}",
           description="Plain-English guides to law and procedure in Delhi’s courts and tribunals, "
                       "written by an advocate practising in Delhi.")

    for a in articles:
        render(a["url"], "article.html", lastmod=a["updated"] or a["date"], a=a,
               schema=article_schema(b, a), og_image=a["og_image"],
               related=([x for x in articles if x is not a and x.get("practice_area") == a.get("practice_area")]
                        + [x for x in articles if x is not a and x.get("practice_area") != a.get("practice_area")])[:3],
               title=a.get("seo_title") or a["title"], og_title=a["title"],
               description=a.get("description", ""))

    for area in b["practice_areas"]:
        extra = HERE / "pages" / "practice" / f"{area['slug']}.md"
        emeta, ebody = read_md(extra) if extra.exists() else ({}, "")
        area_arts = [x for x in articles if x.get("practice_area") == area["slug"]]
        render(f"/practice/{area['slug']}/", "practice.html",
               lastmod=max([x["updated"] or x["date"] for x in area_arts], default=""),
               area=area, body=md_to_html(ebody) if ebody else "", articles=area_arts,
               schema=[breadcrumbs(b, [("Home", "/"), ("Practice areas", "/practice-areas/"),
                                       (area["name"], f"/practice/{area['slug']}/")])],
               title=emeta.get("seo_title") or f"{area['name']} in Delhi | {b['name']}, {b['title']}",
               description=emeta.get("description") or area["summary"])

    render("/404.html", "404.html", out_file="404.html", articles=articles, robots="noindex",
           title=f"Page not found | {b['name']}", description="This page does not exist.")

    write_seo_files(b, urls, articles)
    (DIST / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages: serve files as-is
    print(f"Built {len(urls)} pages → {DIST}")


def flat(b: dict) -> dict:
    return {"name": b["name"], "title": b["title"], "city": b["primary_city"],
            "email": b["contact"].get("email", ""), "phone": b["contact"].get("phone", "")}


def write_seo_files(b: dict, urls: list[tuple[str, str]], articles: list[dict]) -> None:
    base = b["site_url"].rstrip("/")
    items = "\n".join(
        f"  <url><loc>{base}{u}</loc>" + (f"<lastmod>{m}</lastmod>" if m else "") + "</url>"
        for u, m in urls)
    (DIST / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{items}\n</urlset>\n',
        encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /engine/\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")

    # RSS feed — lets readers and aggregators follow new guides.
    entries = []
    for a in articles[:20]:
        d = datetime.strptime((a["updated"] or a["date"])[:10], "%Y-%m-%d").replace(hour=10)
        entries.append(
            "  <item>\n"
            f"    <title>{escape(a['title'])}</title>\n"
            f"    <link>{base}{a['url']}</link>\n"
            f"    <guid isPermaLink=\"true\">{base}{a['url']}</guid>\n"
            f"    <pubDate>{format_datetime(d.astimezone())}</pubDate>\n"
            f"    <category>{escape(a.get('area_name', ''))}</category>\n"
            f"    <description>{escape(a.get('summary') or a.get('description', ''))}</description>\n"
            "  </item>")
    (DIST / "feed.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0">\n<channel>\n'
        f"  <title>{escape(b['name'])}, {escape(b['title'])}: legal guides</title>\n"
        f"  <link>{base}/</link>\n"
        f"  <description>Plain-English guides on law and procedure in {escape(b['primary_city'])}.</description>\n"
        "  <language>en-IN</language>\n" + "\n".join(entries) + "\n</channel>\n</rss>\n",
        encoding="utf-8")

    # llms.txt — a plain index that AI assistants can read to understand the site.
    lines = [f"# {b['name']}, {b['title']}", "",
             f"> {b['name']} is an advocate practising in {b['primary_city']}, India. This site has "
             "educational guides on Indian law and procedure. Content is general information, not legal advice.", "",
             "## Practice areas"]
    lines += [f"- [{a['name']}]({base}/practice/{a['slug']}/): {a['summary']}" for a in b["practice_areas"]]
    lines += ["", "## Guides"]
    lines += [f"- [{a['title']}]({base}{a['url']}): {a.get('summary', '')}" for a in articles]
    lines += ["", "## About", f"- [About {b['name']}]({base}/about/)", f"- [Contact]({base}/contact/)"]
    (DIST / "llms.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
