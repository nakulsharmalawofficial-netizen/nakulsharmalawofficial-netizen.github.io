#!/usr/bin/env python3
"""Orchestrator — runs the agents in order and keeps you in the approval loop.

FREE MODE (budget: free in config/brand.yaml — no API, ₹0):
    python pipeline.py seed              # load 30 ready article topics
    python pipeline.py prompt            # make a copy-paste prompt for the next topic
    python pipeline.py prompt --topic "Can a bank seize my salary account?" --area banking-drt-sarfaesi
    python pipeline.py import            # import answers saved in content/inbox/*.md

PAID MODE (budget: economy / standard / premium — needs ANTHROPIC_API_KEY):

    python pipeline.py research          # find new article ideas
    python pipeline.py draft --count 2   # write + compliance-check + SEO the next ideas
    python pipeline.py list              # see drafts waiting for you
    python pipeline.py approve <slug>    # approve a draft -> also creates Shorts/LinkedIn pack
    python pipeline.py social <slug>     # (re)make the Shorts/LinkedIn pack for an approved article
    python pipeline.py reject <slug>
    python pipeline.py build             # build the website into site_builder/dist
    python pipeline.py publish           # build + copy the website to the repository root
    python pipeline.py daily             # what the scheduler runs every day
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import date

from agents import free
from agents.common import (
    APPROVED, DRAFTS, REJECTED, SOCIAL, brand, log, read_md, slugify, today, write_md,
)


def is_free() -> bool:
    return brand().get("budget", "free") == "free"


def need_paid(name: str) -> None:
    if is_free():
        sys.exit(f"'{name}' uses the paid API. You are in free mode — use: "
                 "python pipeline.py prompt  →  paste into a free AI chat  →  python pipeline.py import")


def load_ideas() -> list[dict]:
    from agents.research import load_ideas as _load
    return _load()


def save_ideas(ideas: list[dict]) -> None:
    from agents.research import save_ideas as _save
    _save(ideas)


# ── Free mode ─────────────────────────────────────────────────────────────────

def cmd_seed(args) -> None:
    ideas = load_ideas()
    n = free.seed_ideas(ideas)
    save_ideas(ideas)
    log(f"✅ {n} topics added. Next: python pipeline.py prompt")


def cmd_prompt(args) -> None:
    ideas = load_ideas()
    if args.topic:
        areas = [a["slug"] for a in brand()["practice_areas"]]
        if args.area not in areas:
            sys.exit(f"--area must be one of: {', '.join(areas)}")
        idea = {"title": args.topic, "target_query": args.topic, "practice_area": args.area,
                "angle": "Answer this question clearly and practically for a person in Delhi.",
                "why_now": "requested", "sources": [], "slug": slugify(args.topic),
                "status": "new", "found_on": today()}
        ideas.append(idea)
        queue = [idea]
    else:
        queue = [i for i in ideas if i.get("status") == "new"][: args.count]
        if not queue:
            sys.exit("No topics left. Run: python pipeline.py seed  (or use --topic)")
    free.INBOX.mkdir(parents=True, exist_ok=True)
    for idea in queue:
        path = free.article_prompt(idea)
        idea["status"] = "prompted"
        log(f"📋 Prompt ready → {path}")
        log(f"   1. Open it, copy everything, paste into claude.ai / Gemini / ChatGPT (free).")
        log(f"   2. Save the answer as  content/inbox/{idea['slug']}.md")
        log(f"   3. Run: python pipeline.py import")
    save_ideas(ideas)


def cmd_import(args) -> None:
    files = sorted(free.INBOX.glob("*.md"))
    if not files:
        sys.exit("No answers in content/inbox/. Save the AI's answer there as <slug>.md")
    ideas = load_ideas()
    done = free.INBOX / "done"
    done.mkdir(exist_ok=True)
    for f in files:
        free.import_answer(f, ideas)
        shutil.move(f, done / f.name)
    save_ideas(ideas)
    log("Next: read the draft, then python pipeline.py approve <slug>")


# ── Paid mode ─────────────────────────────────────────────────────────────────

def cmd_research(args) -> None:
    need_paid("research")
    from agents import research
    research.run(n=args.n)


def cmd_draft(args) -> None:
    need_paid("draft")
    from agents import research
    ideas = research.load_ideas()
    queue = [i for i in ideas if i.get("status") == "new"]
    if not queue:
        log("No new ideas. Run: python pipeline.py research")
        return
    for idea in queue[: args.count]:
        try:
            draft_one(idea)
            idea["status"] = "drafted"
        except Exception as e:  # keep going with the next idea
            log(f"❌ Failed on '{idea['title']}': {e}")
            idea["status"] = "failed"
        research.save_ideas(ideas)


def draft_one(idea: dict) -> None:
    from agents import compliance, seo, writer
    article = writer.run(idea)
    rev = compliance.review(article, "article")
    if rev.verdict == "reject":
        path = REJECTED / f"{idea['slug']}.md"
        write_md(path, {"title": idea["title"], "issues": [i.model_dump() for i in rev.issues]}, article)
        log(f"🚫 Compliance rejected it → {path}")
        return
    article = rev.corrected_text or article

    title, body = split_title(article, idea["title"])
    meta = seo.run(article, idea["practice_area"])
    slug = slugify(meta.slug) or idea["slug"]

    front = {
        "title": title,
        "slug": slug,
        "date": today(),
        "practice_area": idea["practice_area"],
        "seo_title": meta.seo_title,
        "description": meta.meta_description,
        "keywords": meta.keywords,
        "summary": meta.summary,
        "faqs": [f.model_dump() for f in meta.faqs],
        "sources": idea.get("sources", []),
        "review": {
            "verdict": rev.verdict,
            "issues_fixed": [f"{i.category}: {i.problem} → {i.fix}" for i in rev.issues],
            "please_verify": rev.facts_to_verify,
        },
    }
    path = DRAFTS / f"{slug}.md"
    write_md(path, front, body)
    log(f"📝 Draft ready for your review → {path}")
    if rev.facts_to_verify:
        log("   Please verify before approving:")
        for f in rev.facts_to_verify:
            log(f"   • {f}")


def split_title(md: str, fallback: str) -> tuple[str, str]:
    m = re.match(r"\s*#\s+(.+?)\n", md)
    if m:
        return m.group(1).strip(), md[m.end():].strip()
    return fallback, md


def cmd_list(args) -> None:
    drafts = sorted(DRAFTS.glob("*.md"))
    if not drafts:
        print("No drafts waiting.")
    for p in drafts:
        meta, _ = read_md(p)
        r = meta.get("review", {})
        print(f"• {p.stem}\n    {meta.get('title')}\n    compliance: {r.get('verdict')} | "
              f"to verify: {len(r.get('please_verify', []))} item(s)")
    print(f"\nPublished: {len(list(APPROVED.glob('*.md')))} article(s)")


def cmd_approve(args) -> None:
    src = DRAFTS / f"{args.slug}.md"
    if not src.exists():
        sys.exit(f"No draft named {args.slug}. Run: python pipeline.py list")
    meta, body = read_md(src)
    meta["date"] = today()
    meta.pop("review", None)          # internal notes never go on the website
    write_md(APPROVED / src.name, meta, body)
    src.unlink()
    log(f"✅ Approved → {APPROVED / src.name}")

    want = brand().get("cadence", {}).get("social_pack_on_approve", True)
    if is_free():
        log(f"🎬 Shorts/LinkedIn prompt → {free.social_prompt(meta, body)}  (paste into a free AI chat)")
    elif want and not args.no_social:
        make_social(meta, body)
    else:
        log(f"   (Shorts scripts skipped. Make them later: python pipeline.py social {meta['slug']})")


def cmd_social(args) -> None:
    src = APPROVED / f"{args.slug}.md"
    if not src.exists():
        sys.exit(f"No approved article named {args.slug}.")
    if is_free():
        log(f"🎬 Shorts/LinkedIn prompt → {free.social_prompt(*read_md(src))}")
    else:
        make_social(*read_md(src))


def make_social(meta: dict, body: str) -> None:
    from agents import compliance, social
    pack = social.run(body, meta["title"])
    link = f"{brand()['site_url'].rstrip('/')}/insights/{meta['slug']}/"
    md = [f"# Social pack — {meta['title']}", f"Article link: {link}", ""]
    for n, s in enumerate(pack.shorts, 1):
        md += [f"## Short #{n}", f"**Hook:** {s.hook}", "", "**Script:**", s.script, "",
               f"**Caption:** {s.caption}", "", "**B-roll:** " + "; ".join(s.b_roll_ideas), ""]
    md += ["## LinkedIn post", pack.linkedin_post.replace("{LINK}", link), "", "## X thread"]
    md += [f"{i}. {t}" for i, t in enumerate(pack.x_thread, 1)]
    text = "\n".join(md)

    rev = compliance.review(text, "social media pack and video scripts")
    text = rev.corrected_text or text
    out = SOCIAL / f"{meta['slug']}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    log(f"🎬 Shorts scripts + posts → {out}")


def cmd_reject(args) -> None:
    src = DRAFTS / f"{args.slug}.md"
    REJECTED.mkdir(parents=True, exist_ok=True)
    shutil.move(src, REJECTED / src.name)
    log(f"Moved to {REJECTED / src.name}")


def cmd_build(args) -> None:
    from site_builder import build
    build.main()


def cmd_publish(args) -> None:
    """Build the site and copy it to the repository root (GitHub Pages serves main /)."""
    from pathlib import Path
    from site_builder import build
    build.main()
    engine = Path(__file__).resolve().parent
    site_root = engine.parent
    if not (site_root / ".git").exists():
        sys.exit(f"{site_root} is not the website repository; nothing published.")
    for item in build.DIST.iterdir():
        target = site_root / item.name
        if target.resolve() == engine:
            continue
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)
    log(f"🌐 Website files updated in {site_root}. Commit and push to publish.")


def cmd_daily(args) -> None:
    days = brand().get("cadence", {}).get("run_on_days") or []
    if days and date.today().strftime("%a").lower() not in [d.lower()[:3] for d in days]:
        log(f"Not a content day (runs on {', '.join(days)}). Nothing to do.")
        return
    if is_free():
        args.topic, args.count = None, brand().get("cadence", {}).get("articles_per_run", 1)
        ideas = load_ideas()
        if not any(i.get("status") == "new" for i in ideas):
            free.seed_ideas(ideas); save_ideas(ideas)
        cmd_prompt(args)
        return
    from agents import research
    ideas = research.load_ideas()
    if sum(1 for i in ideas if i.get("status") == "new") < 3:
        research.run(n=8)
    args.count = brand().get("cadence", {}).get("articles_per_run", 1)
    cmd_draft(args)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed").set_defaults(f=cmd_seed)
    s = sub.add_parser("prompt"); s.add_argument("--count", type=int, default=1)
    s.add_argument("--topic"); s.add_argument("--area", default="civil-litigation"); s.set_defaults(f=cmd_prompt)
    sub.add_parser("import").set_defaults(f=cmd_import)
    s = sub.add_parser("research"); s.add_argument("--n", type=int, default=8); s.set_defaults(f=cmd_research)
    s = sub.add_parser("draft"); s.add_argument("--count", type=int, default=1); s.set_defaults(f=cmd_draft)
    sub.add_parser("list").set_defaults(f=cmd_list)
    s = sub.add_parser("approve"); s.add_argument("slug"); s.add_argument("--no-social", action="store_true")
    s.set_defaults(f=cmd_approve)
    s = sub.add_parser("social"); s.add_argument("slug"); s.set_defaults(f=cmd_social)
    s = sub.add_parser("reject"); s.add_argument("slug"); s.set_defaults(f=cmd_reject)
    sub.add_parser("build").set_defaults(f=cmd_build)
    sub.add_parser("publish").set_defaults(f=cmd_publish)
    sub.add_parser("daily").set_defaults(f=cmd_daily)
    args = p.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
