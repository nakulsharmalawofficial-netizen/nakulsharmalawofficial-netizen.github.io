"""Free topic finder: what people type into Google in India about these subjects.
Shows real autocomplete questions, not search volumes. Writes topics.md. No key needed."""
import datetime as dt, json, os
import requests

SEEDS = ["cheque bounce", "FIR", "bail", "legal notice", "consumer complaint", "divorce procedure india", "maintenance case",
         "property dispute", "bank recovery notice", "cyber fraud complaint", "tenant eviction delhi", "BNSS section"]
H = os.path.dirname(os.path.abspath(__file__))


def suggest(q):
    r = requests.get("https://suggestqueries.google.com/complete/search",
                     params={"client": "firefox", "hl": "en", "gl": "in", "q": q}, timeout=20)
    r.raise_for_status()
    return json.loads(r.content.decode(r.encoding or "utf-8", "replace"))[1]


def main():
    if os.path.exists(f"{H}/topics.md") and str(dt.date.today()) in open(f"{H}/topics.md", encoding="utf-8").readline():
        print("already updated today"); return
    old = set(json.load(open(f"{H}/seen_topics.json", encoding="utf-8"))) if os.path.exists(f"{H}/seen_topics.json") else set()
    out, seen = [f"# लोग अभी क्या खोज रहे हैं ({dt.date.today()})\n", "🆕 = पिछली बार सूची में नहीं था\n"], set(old)
    good = 0
    for s in SEEDS:
        try: got = [g for q in (s, "how " + s, s + " kaise") for g in suggest(q)]
        except Exception as e: print("skipped", s, type(e).__name__); continue
        got = list(dict.fromkeys(got))[:10]
        if not got: continue
        good += 1; out.append(f"\n## {s}\n")
        out += [f"- {'🆕 ' if old and g not in old else ''}{g}" for g in got]; seen |= set(got)
    if not good: raise SystemExit("Google gave no suggestions this time; topics.md left as it was")
    open(f"{H}/topics.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
    json.dump(sorted(seen), open(f"{H}/seen_topics.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(good, "subjects updated")


if __name__ == "__main__":
    main()
