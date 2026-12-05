"""Shared helpers for all agents: Claude client, brand config, BCI rules, file IO."""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Type, TypeVar

import anthropic
import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
DRAFTS = CONTENT / "drafts"
APPROVED = CONTENT / "approved"
REJECTED = CONTENT / "rejected"
SOCIAL = CONTENT / "social"
IDEAS_FILE = CONTENT / "ideas.json"

load_dotenv(ROOT / ".env")

FALLBACK_BETA = "server-side-fallback-2026-07-01"

# ── Budget profiles ───────────────────────────────────────────────────────────
# Choose one in config/brand.yaml →  budget: economy | standard | premium
# Each role gets (model, effort). Haiku cannot run web search, so it is only used
# for the small formatting jobs (structuring ideas, SEO metadata).
OPUS, SONNET, HAIKU = "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"
PROFILES = {
    "economy": {
        "research": (SONNET, "low"),    "structure": (HAIKU, "low"),
        "writer": (SONNET, "medium"),   "compliance": (SONNET, "high"),
        "seo": (HAIKU, "low"),          "social": (SONNET, "low"),
        "search_uses": 4,
    },
    "standard": {
        "research": (SONNET, "medium"), "structure": (HAIKU, "low"),
        "writer": (OPUS, "medium"),     "compliance": (OPUS, "high"),
        "seo": (HAIKU, "low"),          "social": (SONNET, "medium"),
        "search_uses": 6,
    },
    "premium": {
        "research": (OPUS, "medium"),   "structure": (OPUS, "low"),
        "writer": (OPUS, "high"),       "compliance": (OPUS, "high"),
        "seo": (OPUS, "low"),           "social": (OPUS, "medium"),
        "search_uses": 8,
    },
}

client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env / .env

T = TypeVar("T", bound=BaseModel)


def brand() -> dict:
    return yaml.safe_load((ROOT / "config" / "brand.yaml").read_text(encoding="utf-8"))


def profile() -> dict:
    name = brand().get("budget", "economy")
    if name not in PROFILES:
        raise SystemExit(f"budget must be one of {list(PROFILES)}, got {name!r}")
    return PROFILES[name]


def _request_args(role: str) -> dict:
    """Model + effort for a role; server-side refusal fallback where supported."""
    model, effort = profile()[role]
    args = {"model": model, "output_config": {"effort": effort}}
    if model != HAIKU:  # Haiku has no server-side fallback
        args.update(betas=[FALLBACK_BETA], fallbacks="default")
    return args


def today() -> str:
    return date.today().isoformat()


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:80].rstrip("-")


# ── Bar Council of India guard-rails ──────────────────────────────────────────
# Rule 36, BCI Rules (Part VI, Ch. II, Sec. IV): advocates may not solicit work or
# advertise. Since the 2008 amendment, a website may carry name, contact details,
# enrollment, qualifications and areas of practice. Educational content is fine.
BCI_RULES = """\
You are producing content for an Indian advocate. Everything must comply with
Rule 36 of the Bar Council of India Rules (no solicitation, no advertising).

ALLOWED: neutral, educational explanation of law and procedure; explaining
judgments; general process guides; the advocate's name, contact details,
qualifications and areas of practice stated factually.

FORBIDDEN (must never appear):
- Superlatives or rankings about the advocate: "best", "top", "No. 1", "leading",
  "expert", "renowned", "most experienced", "specialist" used as a claim.
- Promises or predictions of outcome: "guaranteed", "100%", "we will win",
  "get bail fast", success rates, past case results or wins.
- Client testimonials, reviews, ratings, or names of clients.
- Fee information, discounts, "free consultation", offers, or urgency
  ("call now", "limited slots").
- Direct appeals to hire: "hire me", "contact us to win", "book now".
  (A neutral line such as "For advice on your specific facts, consult an
  advocate." is acceptable.)
- Disparaging other advocates or courts. Comments on sub-judice matters.
- Pictures/descriptions of the advocate in a way that promotes rather than informs.

BCI SOCIAL MEDIA CIRCULAR (17 July 2026) — also binding on every post and video:
- No reels, videos, photos or clips filmed in or showing court premises,
  courtrooms, proceedings or chambers. Never clip, edit or re-use live-streamed
  court proceedings.
- No client information of any kind: no "a client of mine", no case stories,
  strategy, pleadings, drafts or settlement talks, even anonymised.
- No AI-generated images, deepfakes or voice clones of judges, courts,
  advocates, litigants or proceedings.
- No sensational, misleading or "manufactured authority" content; no claims of
  appearances that did not happen. Neutral legal awareness and accurate
  case-law updates only.
- Videos: film at a desk or bookshelf, in ordinary formal clothes (no robes or
  bands), never inside a court complex.

ACCURACY: Indian criminal law changed on 1 July 2024: IPC -> Bharatiya Nyaya
Sanhita (BNS), CrPC -> Bharatiya Nagarik Suraksha Sanhita (BNSS), Evidence Act ->
Bharatiya Sakshya Adhiniyam (BSA). Use the new law and mention the old section
in brackets where helpful. Never invent case names, citations, section numbers,
limitation periods or fees. If unsure, say so or leave it out.
"""

BANNED_PATTERNS = [
    r"\bbest\b", r"\btop[- ]?(rated|lawyer|advocate|\d+)\b", r"\bno\.?\s?1\b", r"\bnumber one\b",
    r"\bguarantee", r"\b100\s?%", r"\bwin your case\b", r"\bsuccess rate\b",
    r"\bfree consultation\b", r"\bdiscount\b", r"\bcall now\b", r"\bhire (me|us)\b",
    r"\brenowned\b", r"\bleading (lawyer|advocate)\b", r"\btestimonial", r"\bcheapest\b",
    r"\baffordable fees?\b", r"\bexpert (lawyer|advocate)\b",
    r"\bspecialist (lawyer|advocate)\b", r"\bdm (me|us)\b", r"\bbook (a|your) (consultation|appointment|slot)\b",
    r"\bwhatsapp (me|us)\b", r"\bmy client\b", r"\bour client\b", r"\bcase won\b", r"\bwon (the|my|our) case\b",
]


def banned_hits(text: str) -> list[str]:
    """Deterministic second line of defence after the Compliance agent."""
    hits = []
    for pat in BANNED_PATTERNS:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            start = max(0, m.start() - 40)
            hits.append(f"'{m.group(0)}' … {text[start:m.end() + 40].strip()!r}")
    return hits


# ── Claude calls ──────────────────────────────────────────────────────────────

def _check(msg) -> None:
    if msg.stop_reason == "refusal":
        cat = getattr(msg.stop_details, "category", None) if msg.stop_details else None
        raise RuntimeError(f"Claude declined this request (category={cat}).")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Response hit max_tokens and was cut off; raise max_tokens.")


def _text(msg) -> str:
    return "".join(b.text for b in msg.content if b.type == "text").strip()


def ask(
    role: str,
    system: str,
    prompt: str,
    *,
    web_search: bool = False,
    max_tokens: int = 64000,
) -> str:
    """Streamed request; optional web search; handles pause_turn. Returns text."""
    messages = [{"role": "user", "content": prompt}]
    tools = ([{"type": "web_search_20260209", "name": "web_search",
               "max_uses": profile()["search_uses"]}] if web_search else [])
    for _ in range(6):  # pause_turn continuations
        with client.beta.messages.stream(
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            tools=tools,
            **_request_args(role),
        ) as stream:
            msg = stream.get_final_message()
        if msg.stop_reason == "pause_turn":
            messages = [messages[0], {"role": "assistant", "content": msg.content}]
            continue
        _check(msg)
        return _text(msg)
    raise RuntimeError("Too many pause_turn continuations.")


def ask_json(role: str, system: str, prompt: str, schema: Type[T], *,
             max_tokens: int = 32000) -> T:
    """Structured output validated against a Pydantic model."""
    args = _request_args(role)
    args["output_config"]["format"] = {"type": "json_schema",
                                       "schema": _strict(schema.model_json_schema())}
    with client.beta.messages.stream(
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
        **args,
    ) as stream:
        msg = stream.get_final_message()
    _check(msg)
    try:
        return schema.model_validate(json.loads(_text(msg)))
    except (json.JSONDecodeError, ValidationError) as e:
        raise RuntimeError(f"Invalid structured output: {e}") from e


def _strict(schema: dict) -> dict:
    """Structured outputs need additionalProperties:false + all props required."""
    def fix(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"].keys())
            node.pop("title", None)
            node.pop("default", None)
            for v in node.values():
                fix(v)
        elif isinstance(node, list):
            for v in node:
                fix(v)
        return node
    return fix(schema)


# ── Front-matter markdown files ───────────────────────────────────────────────

def write_md(path: Path, meta: dict, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fm = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True)
    path.write_text(f"---\n{fm}---\n\n{body.strip()}\n", encoding="utf-8")


def read_md(path: Path) -> tuple[dict, str]:
    raw = path.read_text(encoding="utf-8")
    if raw.startswith("---"):
        _, fm, body = raw.split("---", 2)
        return yaml.safe_load(fm) or {}, body.strip()
    return {}, raw


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)
