"""Agent 3 — BCI Compliance agent.

Reviews every piece of content against Rule 36 and for legal-accuracy risk.
Returns a verdict and a corrected version. Nothing is published without passing
this agent AND your manual approval.
"""

from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel

from .common import BCI_RULES, ask_json, banned_hits, log


class Issue(BaseModel):
    quote: str
    problem: str
    category: Literal["solicitation", "advertising", "accuracy", "sub_judice", "tone", "other"]
    fix: str


class Review(BaseModel):
    verdict: Literal["pass", "fixed", "reject"]
    issues: List[Issue]
    facts_to_verify: List[str]   # claims a human (you) should double-check before approving
    corrected_text: str          # full corrected content ("" if reject)


SYSTEM = (
    "You are a strict professional-conduct and accuracy reviewer for an Indian "
    "advocate's public content.\n\n" + BCI_RULES + """
TASK
- Find every sentence that breaches the rules above, plus any legal statement that
  looks wrong, outdated (e.g. IPC/CrPC cited as current law) or unverifiable.
- verdict = "pass" if nothing needed changing; "fixed" if you corrected it;
  "reject" if the piece is fundamentally promotional or unsafe.
- corrected_text = the complete content with all fixes applied, same format
  (Markdown / script) and same length. Keep everything that was fine unchanged.
- facts_to_verify = the specific sections, dates, limitation periods, fees and
  case citations a lawyer should double-check before publishing.
"""
)


def review(content: str, kind: str = "article") -> Review:
    log(f"⚖️  Compliance agent: reviewing {kind}…")
    result = ask_json("compliance", SYSTEM, f"Content type: {kind}\n\n<content>\n{content}\n</content>",
                      Review, max_tokens=64000)
    text = result.corrected_text or content
    leftovers = banned_hits(text)
    if leftovers:
        # Regex is a blunt check (e.g. "best interest of the child" is fine);
        # surface them for your review rather than blocking.
        result.facts_to_verify = [f"Wording check: {h}" for h in leftovers] + result.facts_to_verify
    return result
