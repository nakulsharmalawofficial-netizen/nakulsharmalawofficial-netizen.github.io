"""Agent 1 — Research / Trend agent.

Finds the legal questions people in Delhi are actually searching for, plus fresh
judgments worth explaining, and turns them into a queue of article ideas.
"""

from __future__ import annotations

import json
from typing import List

from pydantic import BaseModel

from .common import BCI_RULES, IDEAS_FILE, ask, ask_json, brand, log, slugify, today


class Idea(BaseModel):
    title: str
    target_query: str          # what a person types into Google / ChatGPT
    practice_area: str         # one of brand.yaml practice_areas[].slug
    angle: str                 # what the article will explain, in one or two lines
    why_now: str               # trend, new judgment, rule change, seasonal
    sources: List[str]         # URLs found during research


class IdeaList(BaseModel):
    ideas: List[Idea]


def run(n: int = 8) -> list[dict]:
    b = brand()
    areas = "\n".join(f"- {a['slug']}: {a['name']}" for a in b["practice_areas"])
    existing = load_ideas()
    seen = {i["title"].lower() for i in existing}

    system = (
        "You are a legal-content research analyst for an advocate practising in "
        f"{b['primary_city']}, India. You find what ordinary people and small businesses "
        "are worried about and searching for, and recent court developments worth "
        "explaining in plain English.\n\n" + BCI_RULES
    )
    prompt = f"""Today is {today()}.

Use web search to find {n} article opportunities for these practice areas:
{areas}

Look for:
1. Questions people ask online (Google "People also ask", Quora, Reddit r/LegalAdviceIndia,
   news comment threads) about problems in Delhi: bank recovery notices, consumer
   complaints against builders/airlines/e-commerce, cheque bounce, bail, property
   disputes, GST/customs notices, insolvency of a company that owes them money.
2. Judgments of the Supreme Court, Delhi High Court, NCLAT, NCDRC from the last 60 days
   that change what a normal person should do.
3. New rules, circulars, limitation or procedure changes.

Prefer specific, long-tail questions ("how to reply to SARFAESI 13(2) notice") over
broad ones ("banking law"). Avoid these already-planned titles: {sorted(seen)[:60]}

Write your findings as a numbered list. For each: a working title, the exact search
query a person would type, the practice-area slug, the angle, why now, and source URLs."""

    log("🔎 Research agent: searching the web…")
    notes = ask("research", system, prompt, web_search=True)

    log("🧾 Research agent: structuring ideas…")
    result = ask_json(
        "structure",
        "Convert research notes into structured article ideas. Keep only ideas that "
        "are educational and BCI-compliant. Use only the practice-area slugs given.",
        f"Allowed slugs: {[a['slug'] for a in b['practice_areas']]}\n\nNOTES:\n{notes}",
        IdeaList,
    )

    added = []
    for idea in result.ideas:
        if idea.title.lower() in seen:
            continue
        d = idea.model_dump()
        d.update(slug=slugify(idea.title), status="new", found_on=today())
        existing.append(d)
        added.append(d)
        seen.add(idea.title.lower())
    save_ideas(existing)
    log(f"✅ {len(added)} new ideas added to {IDEAS_FILE.relative_to(IDEAS_FILE.parent.parent)}")
    return added


def load_ideas() -> list[dict]:
    if IDEAS_FILE.exists():
        return json.loads(IDEAS_FILE.read_text(encoding="utf-8"))
    return []


def save_ideas(ideas: list[dict]) -> None:
    IDEAS_FILE.parent.mkdir(parents=True, exist_ok=True)
    IDEAS_FILE.write_text(json.dumps(ideas, indent=2, ensure_ascii=False), encoding="utf-8")
