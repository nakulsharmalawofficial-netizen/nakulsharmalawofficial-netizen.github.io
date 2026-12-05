"""Agent 6 — Social / Video agent.

Repurposes an approved article into a 45–60s YouTube Short / Instagram Reel
script (you record it on camera), a LinkedIn post and an X thread.
"""

from __future__ import annotations

from typing import List

from pydantic import BaseModel

from .common import BCI_RULES, ask_json, brand, log


class ShortScript(BaseModel):
    hook: str                 # first 3 seconds, spoken
    script: str               # full spoken script, ~130 words, with [on-screen text] cues
    caption: str              # for YouTube/Instagram, educational, with 5–8 hashtags
    b_roll_ideas: List[str]


class SocialPack(BaseModel):
    shorts: List[ShortScript]          # 2 different shorts from the same article
    linkedin_post: str                 # 150–250 words, professional, ends with article link placeholder {LINK}
    x_thread: List[str]                # 4–7 posts, each <= 270 chars


def run(article_md: str, title: str) -> SocialPack:
    b = brand()
    log("🎬 Social agent: writing Shorts scripts and posts…")
    return ask_json(
        "social",
        f"You turn legal articles into short educational videos and posts presented by "
        f"{b['name']}, {b['title']} ({b['primary_city']}). He speaks on camera in clear, "
        "simple English. The tone is a knowledgeable lawyer explaining a common problem "
        "to a friend: calm, practical, no fear-mongering, no self-promotion, no "
        "'call me' / 'DM me'. A neutral close like 'Full guide linked in bio' is fine.\n\n"
        + BCI_RULES,
        f"Article title: {title}\n\nARTICLE:\n{article_md}",
        SocialPack,
    )
