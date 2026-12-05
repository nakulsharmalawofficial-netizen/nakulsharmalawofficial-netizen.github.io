"""Agent 4+5 — SEO & AI-search (GEO) agent.

Produces the metadata that makes an article rank on Google and get cited by
ChatGPT / Gemini / Google AI Overviews: title tag, meta description, slug,
keywords, FAQ schema, and a short quotable summary.
"""

from __future__ import annotations

from typing import List

from pydantic import BaseModel

from .common import BCI_RULES, ask_json, brand, log


class FAQ(BaseModel):
    question: str
    answer: str


class SEOMeta(BaseModel):
    seo_title: str            # <= 60 chars, includes main query + "Delhi" where natural
    meta_description: str     # <= 155 chars, factual, no promotion
    slug: str                 # short, lowercase, hyphenated
    keywords: List[str]       # 5–10 long-tail queries, Delhi-local where relevant
    summary: str              # 2-sentence quotable answer for AI search
    faqs: List[FAQ]           # copied/condensed from the article's FAQ section
    related_practice_area: str


def run(article_md: str, practice_area: str) -> SEOMeta:
    b = brand()
    log("📈 SEO agent: building metadata…")
    return ask_json(
        "seo",
        "You are an SEO and generative-engine-optimisation specialist for an Indian "
        "advocate's educational website. Optimise for local Delhi search intent and for "
        "being cited by AI assistants. Never add promotional claims.\n\n" + BCI_RULES,
        f"Site: {b['site_url']}\nCity: {b['primary_city']}\nPractice area slug: {practice_area}\n\n"
        f"ARTICLE:\n{article_md}",
        SEOMeta,
    )
