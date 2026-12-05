"""FREE MODE — zero API cost.

Nothing here calls a paid API. The system:
  1. keeps a ready list of article topics (STARTER_IDEAS, no web research cost),
  2. writes a complete, BCI-safe prompt you paste into any free AI chat
     (claude.ai free plan, Gemini, ChatGPT free) or into Claude Code if you
     already have a Claude plan,
  3. imports the answer you paste back, runs the free BCI word check, builds the
     SEO metadata locally, and saves it as a draft for your approval.
"""

from __future__ import annotations

import re
from pathlib import Path

from .common import (
    BCI_RULES, CONTENT, DRAFTS, banned_hits, brand, log, slugify, today, write_md,
)
from .writer import STYLE

PROMPTS = CONTENT / "prompts"
INBOX = CONTENT / "inbox"

# (title, search query, practice-area slug, angle)
STARTER_IDEAS = [
    ("How to reply to a SARFAESI Section 13(2) demand notice", "sarfaesi 13(2) notice reply", "banking-drt-sarfaesi",
     "What the notice means, the objection under 13(3A), and what the bank must do next."),
    ("How to file a Securitisation Application before DRT Delhi under Section 17", "section 17 sarfaesi application drt delhi", "banking-drt-sarfaesi",
     "Who can file, time limit, which DRT in Delhi, documents, and interim relief."),
    ("Bank took symbolic possession of my house: what happens now?", "symbolic possession sarfaesi what next", "banking-drt-sarfaesi",
     "Symbolic vs physical possession, Section 14 DM/CMM orders, auction notice and redemption."),
    ("One Time Settlement (OTS) with a bank: how it works and what to check", "bank one time settlement process india", "banking-drt-sarfaesi",
     "OTS schemes, negotiating, written sanction, effect on CIBIL and pending DRT cases."),
    ("How to file a consumer complaint in Delhi: step-by-step guide", "how to file consumer complaint delhi", "consumer-disputes",
     "Pecuniary jurisdiction, e-Jagriti filing, fees, documents and timelines under the 2019 Act."),
    ("Builder delayed possession of flat: remedies before Consumer Commission and RERA", "builder delay possession compensation delhi", "consumer-disputes",
     "Choosing between Consumer Commission and RERA, refund vs compensation, key judgments."),
    ("Flight cancelled or delayed: your rights and how to claim compensation in India", "flight cancelled compensation india consumer complaint", "consumer-disputes",
     "DGCA passenger charter, airline grievance steps, and when a consumer complaint makes sense."),
    ("Insurance claim rejected: how to challenge it in India", "insurance claim rejected what to do india", "consumer-disputes",
     "Insurer grievance cell, Insurance Ombudsman, Consumer Commission; health and motor claims."),
    ("E-commerce refund not received: complaint options in India", "online shopping refund not received complaint", "consumer-disputes",
     "National Consumer Helpline, e-commerce rules, and filing on e-Daakhil."),
    ("Company owes me money: can I file insolvency under IBC Section 9?", "operational creditor section 9 ibc", "insolvency-nclt-nclat",
     "Demand notice under Section 8, pre-existing dispute, threshold, NCLT New Delhi benches."),
    ("Homebuyer's guide to filing a claim when a builder goes into insolvency", "homebuyer claim cirp builder insolvency", "insolvency-nclt-nclat",
     "Form CA, financial creditor status, claims to the IRP, and the committee of creditors."),
    ("Personal guarantor insolvency: what it means if you guaranteed a company loan", "personal guarantor insolvency ibc", "insolvency-nclt-nclat",
     "Section 95 applications, moratorium, and what guarantors should do on receiving notice."),
    ("How to appeal an NCLT order before NCLAT: time limits and process", "appeal against nclt order nclat limitation", "insolvency-nclt-nclat",
     "Section 61 IBC / Section 421 Companies Act, limitation, certified copy, filing."),
    ("Received a customs show-cause notice? How to respond", "customs show cause notice reply", "indirect-tax-customs-excise",
     "Reading the SCN, time limits, personal hearing, and appeal to Commissioner (Appeals) and CESTAT."),
    ("How to file an appeal before CESTAT: pre-deposit, limitation and procedure", "cestat appeal pre deposit", "indirect-tax-customs-excise",
     "Pre-deposit rules, Form CA-3 / EA-3, limitation and stay of recovery."),
    ("GST notice received: understanding DRC-01, ASMT-10 and how to reply", "gst notice drc-01 reply", "indirect-tax-customs-excise",
     "Types of GST notices, timelines, and when to go to the appellate authority or High Court."),
    ("Cheque bounce case under Section 138 NI Act: complete procedure in Delhi", "cheque bounce case procedure delhi", "criminal-law",
     "Legal notice within 30 days, 15-day wait, complaint within one month, Delhi courts, interim compensation."),
    ("Received a cheque bounce court summons? What to do next", "cheque bounce summons what to do", "criminal-law",
     "Appearance, bail, plea, compounding, and settlement options."),
    ("Anticipatory bail under BNSS Section 482: how it works", "anticipatory bail bnss 482", "criminal-law",
     "Old Section 438 CrPC vs new BNSS, conditions, Sessions Court vs Delhi High Court."),
    ("Police not registering your FIR in Delhi: what you can do", "police not registering fir delhi", "criminal-law",
     "Zero FIR, e-FIR, complaint to DCP, Magistrate under BNSS Section 175(3)."),
    ("Regular bail after arrest: process under BNSS", "how to get bail after arrest bnss", "criminal-law",
     "Bailable vs non-bailable, default bail, Sessions and High Court bail."),
    ("Quashing of FIR by the Delhi High Court: when is it possible?", "quashing of fir delhi high court", "criminal-law",
     "Inherent powers (BNSS 528 / old CrPC 482), settlement-based quashing, Bhajan Lal categories."),
    ("How to file a money recovery suit in Delhi (Order XXXVII summary suit)", "recovery suit delhi order 37", "civil-litigation",
     "Summary vs ordinary suit, court fee, commercial courts, pre-institution mediation."),
    ("Tenant not vacating property in Delhi: legal options for landlords", "tenant not vacating delhi legal action", "civil-litigation",
     "Delhi Rent Control Act vs Transfer of Property Act, bona fide need eviction, rent agreement issues."),
    ("Property partition among family members in Delhi: process explained", "property partition suit delhi", "civil-litigation",
     "Ancestral vs self-acquired property, partition deed vs suit, daughters' rights."),
    ("Legal notice: when to send one and what it should contain", "how to send legal notice india", "civil-litigation",
     "Purpose, contents, mode of service, and what happens after."),
    ("How to execute a court decree in Delhi once you win a case", "execution of decree delhi", "civil-litigation",
     "Execution petition, attachment, arrest, and common delays."),
    ("Writ petition in the Delhi High Court: when can you file one?", "writ petition delhi high court how to file", "high-court-writs",
     "Article 226, types of writs, alternative remedy rule, and the filing process."),
    ("Special Leave Petition (SLP) to the Supreme Court: basics explained", "slp supreme court procedure", "high-court-writs",
     "Article 136, limitation, condonation of delay, and what happens at admission."),
    ("RTI not answered? Appeals under the Right to Information Act", "rti first appeal second appeal", "high-court-writs",
     "First appeal, CIC second appeal, and when a writ is appropriate."),
]


def seed_ideas(existing: list[dict]) -> int:
    seen = {i["title"].lower() for i in existing}
    added = 0
    for title, query, area, angle in STARTER_IDEAS:
        if title.lower() in seen:
            continue
        existing.append({"title": title, "target_query": query, "practice_area": area,
                         "angle": angle, "why_now": "evergreen", "sources": [],
                         "slug": slugify(title), "status": "new", "found_on": today()})
        added += 1
    return added


OUTPUT_FORMAT = """\
OUTPUT FORMAT (follow exactly so the website can import it):
- Line 1: "# " + the article title.
- Then the article in Markdown.
- Then "## Frequently asked questions" where every question is a "### " heading
  followed by its answer paragraph.
- Then "## Key takeaways" with bullet points.
- Nothing before the title and nothing after the takeaways.
- If the chat can search the web, verify every section, limitation period and
  judgment before using it. If it cannot, leave out anything you are not sure of
  and do NOT invent citations.
"""


def article_prompt(idea: dict) -> Path:
    b = brand()
    area = next((a["name"] for a in b["practice_areas"] if a["slug"] == idea["practice_area"]),
                idea["practice_area"])
    text = f"""You are a careful legal writer producing an educational article for the
website of {b['name']}, {b['title']}, practising mainly in {b['primary_city']}, India.
Today is {today()}.

{BCI_RULES}
{STYLE}
{OUTPUT_FORMAT}
Write the article.
Title: {idea['title']}
Search query people type: {idea['target_query']}
Practice area: {area}
Angle: {idea['angle']}
"""
    PROMPTS.mkdir(parents=True, exist_ok=True)
    path = PROMPTS / f"{idea['slug']}.txt"
    path.write_text(text, encoding="utf-8")
    return path


def social_prompt(meta: dict, body: str) -> Path:
    b = brand()
    link = f"{b['site_url'].rstrip('/')}/insights/{meta['slug']}/"
    text = f"""Turn this legal article into:
1. Two YouTube Shorts / Instagram Reels scripts (45–60 seconds, about 130 words each)
   presented on camera by {b['name']}, {b['title']}, {b['primary_city']}. For each: a
   3-second hook, the spoken script with [on-screen text] cues, and a caption with
   5–8 hashtags.
2. A LinkedIn post (150–250 words) ending with this link: {link}
3. An X thread of 4–7 posts, each under 270 characters.

Tone: a knowledgeable lawyer explaining a common problem to a friend. Calm,
practical, no fear-mongering, no self-promotion, no "call me" / "DM me".

{BCI_RULES}

ARTICLE TITLE: {meta['title']}

ARTICLE:
{body}
"""
    PROMPTS.mkdir(parents=True, exist_ok=True)
    path = PROMPTS / f"{meta['slug']}-social.txt"
    path.write_text(text, encoding="utf-8")
    return path


# ── Importing a pasted answer ─────────────────────────────────────────────────

def _section(md: str, heading: str) -> str:
    m = re.search(rf"^##\s+{heading}.*?$(.*?)(?=^##\s|\Z)", md, flags=re.I | re.M | re.S)
    return m.group(1).strip() if m else ""


def _plain(md: str) -> str:
    md = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    return re.sub(r"[*_`>#]", "", md).strip()


def _clip(text: str, n: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def local_seo(title: str, body: str, idea: dict | None) -> dict:
    paras = [p for p in re.split(r"\n\s*\n", body) if p.strip() and not p.lstrip().startswith(("#", "-", "*", "|"))]
    first = _plain(paras[0]) if paras else title
    sentences = re.split(r"(?<=[.!?])\s+", first)
    faqs = []
    for q, a in re.findall(r"^###\s+(.+?)\n(.*?)(?=^###\s|\Z)", _section(body, "Frequently asked questions"),
                           flags=re.M | re.S):
        faqs.append({"question": _plain(q), "answer": _plain(a)})
    city = brand()["primary_city"]
    seo_title = title if city.lower() in title.lower() or len(title) > 50 else f"{title} | {city}"
    return {
        "seo_title": _clip(seo_title, 65),
        "description": _clip(first, 155),
        "keywords": [idea["target_query"]] if idea else [],
        "summary": _clip(sentences[0], 300),
        "faqs": faqs,
    }


def import_answer(path: Path, ideas: list[dict]) -> Path:
    raw = path.read_text(encoding="utf-8").strip()
    raw = re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", raw)  # chats sometimes wrap in a code block
    m = re.match(r"\s*#\s+(.+?)\n", raw)
    if not m:
        raise SystemExit(f"{path.name}: the first line must be '# Title'.")
    title, body = m.group(1).strip(), raw[m.end():].strip()

    idea = next((i for i in ideas if i["slug"] == path.stem), None) or \
        next((i for i in ideas if i["title"].lower() == title.lower()), None)
    slug = idea["slug"] if idea else slugify(title)
    hits = banned_hits(raw)
    old_law = re.findall(r"\b(?:Section\s+\d+\w*\s+(?:IPC|CrPC)|Indian Penal Code|Code of Criminal Procedure)\b", raw)

    front = {"title": title, "slug": slug, "date": today(),
             "practice_area": idea["practice_area"] if idea else "civil-litigation",
             **local_seo(title, body, idea), "sources": [],
             "review": {"verdict": "free-mode word check only",
                        "please_verify": [f"Wording: {h}" for h in hits]
                        + [f"Old law cited, check BNS/BNSS equivalent: {x}" for x in sorted(set(old_law))]
                        + ["Read the full article yourself: every section number, time limit and case citation."]}}
    out = DRAFTS / f"{slug}.md"
    write_md(out, front, body)
    if idea:
        idea["status"] = "drafted"
    log(f"📝 Imported → {out}")
    for item in front["review"]["please_verify"]:
        log(f"   • {item}")
    return out
