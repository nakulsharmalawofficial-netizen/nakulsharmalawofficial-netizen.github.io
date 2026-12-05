"""Static website generator.

Reads config/brand.yaml, site_builder/pages/*.md and content/approved/*.md and
writes a complete, SEO-ready site to site_builder/dist/ (deploy that folder to
Netlify, Cloudflare Pages or GitHub Pages — all free).
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import date
from pathlib import Path

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape

from agents.common import APPROVED, brand, read_md

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"
MD_EXT = ["extra", "toc", "sane_lists", "smarty"]


def md_to_html(text: str) -> str:
    return markdown.markdown(text, extensions=MD_EXT)


def load_articles() -> list[dict]:
    arts = []
    for p in APPROVED.glob("*.md"):
        meta, body = read_md(p)
        meta["html"] = md_to_html(body)
        meta["url"] = f"/insights/{meta['slug']}/"
        meta["words"] = len(body.split())
        meta["date"] = str(meta.get("date", ""))
        arts.append(meta)
    return sorted(arts, key=lambda a: a["date"], reverse=True)


def person_schema(b: dict) -> dict:
    same_as = [v for v in b.get("social", {}).values() if v]
    return {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": b["name"],
        "jobTitle": b["title"],
        "url": b["site_url"],
        "email": b["contact"].get("email") or None,
        "knowsAbout": [a["name"] for a in b["practice_areas"]],
        "areaServed": {"@type": "City", "name": b["primary_city"]},
        "sameAs": same_as,
    }


def article_schema(b: dict, a: dict) -> list[dict]:
    url = b["site_url"].rstrip("/") + a["url"]
    out = [{
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": a["title"],
        "description": a.get("description", ""),
        "datePublished": a["date"],
        "dateModified": a["date"],
        "author": {"@type": "Person", "name": b["name"], "jobTitle": b["title"], "url": b["site_url"]},
        "mainEntityOfPage": url,
        "keywords": ", ".join(a.get("keywords", [])),
        "inLanguage": "en-IN",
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
    return out


def main() -> None:
    b = brand()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(HERE / "static", DIST / "static")

    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape())
    env.filters["tojson_ld"] = lambda d: json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    articles = load_articles()
    areas = {a["slug"]: a for a in b["practice_areas"]}
    for a in articles:
        a["area_name"] = areas.get(a.get("practice_area"), {}).get("name", "")

    common = dict(b=b, year=date.today().year, areas=b["practice_areas"])
    urls: list[str] = []

    def render(path: str, template: str, **ctx) -> None:
        out = DIST / path.strip("/") / "index.html" if path != "/" else DIST / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(env.get_template(template).render(**common, path=path, **ctx), encoding="utf-8")
        urls.append(path)

    render("/", "index.html", articles=articles[:6], schema=[person_schema(b)],
           title=f"{b['name']}, {b['title']} | Delhi", description=b["tagline"])

    for page in sorted((HERE / "pages").glob("*.md")):
        meta, body = read_md(page)
        body = re.sub(r"<!--.*?-->", "", body, flags=re.S)  # drop TODO notes
        render(f"/{page.stem}/", "page.html", page=meta, html=md_to_html(body.format(**flat(b))),
               title=meta.get("title", page.stem.title()),
               description=meta.get("description", "").format(**flat(b)))

    render("/insights/", "insights.html", articles=articles,
           title="Legal Insights", description="Plain-English guides to law and procedure in Delhi.")

    for a in articles:
        render(a["url"], "article.html", a=a, schema=article_schema(b, a),
               related=[x for x in articles if x is not a and x.get("practice_area") == a.get("practice_area")][:3],
               title=a.get("seo_title") or a["title"], description=a.get("description", ""))

    for area in b["practice_areas"]:
        extra = HERE / "pages" / "practice" / f"{area['slug']}.md"
        body = md_to_html(read_md(extra)[1]) if extra.exists() else ""
        render(f"/practice/{area['slug']}/", "practice.html", area=area, body=body,
               articles=[x for x in articles if x.get("practice_area") == area["slug"]],
               title=f"{area['name']} | {b['name']}, {b['title']}", description=area["summary"])

    write_seo_files(b, urls, articles)
    (DIST / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages: serve files as-is
    print(f"Built {len(urls)} pages → {DIST}")


def flat(b: dict) -> dict:
    return {"name": b["name"], "title": b["title"], "city": b["primary_city"],
            "email": b["contact"].get("email", ""), "phone": b["contact"].get("phone", "")}


def write_seo_files(b: dict, urls: list[str], articles: list[dict]) -> None:
    base = b["site_url"].rstrip("/")
    items = "\n".join(f"  <url><loc>{base}{u}</loc></url>" for u in urls)
    (DIST / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{items}\n</urlset>\n',
        encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /engine/\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    # llms.txt — a plain index that AI assistants can read to understand the site.
    lines = [f"# {b['name']}, {b['title']}", "",
             f"> Educational legal guides on law and procedure in {b['primary_city']}, India.", "",
             "## Practice areas"]
    lines += [f"- [{a['name']}]({base}/practice/{a['slug']}/): {a['summary']}" for a in b["practice_areas"]]
    lines += ["", "## Guides"]
    lines += [f"- [{a['title']}]({base}{a['url']}): {a.get('summary', '')}" for a in articles]
    (DIST / "llms.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
