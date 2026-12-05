"""Agent 2 — Content Writer agent.

Writes one long-form, plain-English article for an idea, verifying law with web
search. Output is Markdown designed to rank on Google and be quoted by AI answers
(clear question headings, short direct answers, an FAQ section).
"""

from __future__ import annotations

from .common import BCI_RULES, ask, brand, log, today

STYLE = """\
WRITING STYLE
- Audience: a worried non-lawyer in Delhi searching on their phone. Plain English,
  short paragraphs, no Latin unless explained.
- Open with a 2–3 sentence direct answer to the search query (this is what Google
  and AI assistants quote).
- Use H2/H3 headings phrased as the questions people ask.
- Give the practical steps: which forum in Delhi, what documents, what timelines
  (only if verified), what it typically involves. Name Delhi forums specifically
  where relevant (e.g. DRT-I/II/III Delhi, Delhi State Consumer Commission,
  Saket / Tis Hazari courts, NCLT New Delhi Bench).
- Cite statutes by section. Cite judgments only if verified via search, with
  court and year. Add source links inline where useful.
- 1,200–1,800 words.
- End with "## Frequently asked questions" (4–6 Q&As, each answer 2–4 sentences),
  then "## Key takeaways" (3–5 bullets).
- Do NOT add a sales pitch. Do NOT mention the author's name in the body; the
  website adds a factual author box and the legal disclaimer automatically.
- Output ONLY the Markdown article, starting with the H1 title. No preamble.
"""


def run(idea: dict) -> str:
    b = brand()
    area = next((a for a in b["practice_areas"] if a["slug"] == idea["practice_area"]), None)
    system = (
        "You are a careful legal writer producing educational articles for the website "
        f"of {b['name']}, {b['title']}, practising mainly in {b['primary_city']}.\n\n"
        + BCI_RULES + "\n" + STYLE
    )
    prompt = f"""Today is {today()}.

Write the article.
Working title: {idea['title']}
Target search query: {idea['target_query']}
Practice area: {area['name'] if area else idea['practice_area']}
Angle: {idea['angle']}
Why now: {idea.get('why_now', '')}
Research sources to start from: {idea.get('sources', [])}

Before writing, use web search to verify every section number, limitation period,
fee and judgment you plan to mention against official or reputable sources
(indiacode.nic.in, sci.gov.in, delhihighcourt.nic.in, livelaw.in, barandbench.com,
ibbi.gov.in, ncdrc.nic.in). Leave out anything you could not verify."""
    log(f"✍️  Writer agent: drafting '{idea['title']}'…")
    return ask("writer", system, prompt, web_search=True)
