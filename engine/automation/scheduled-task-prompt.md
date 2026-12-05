# Automatic content task (Claude Code scheduled task, no API cost)

Runs every Monday, Wednesday and Friday at 10:47 IST in a fresh Claude Code
session, using your existing Claude plan. Each run prepares ONE new article and
opens a pull request. **Nothing goes live until you merge the pull request.**
Merging = approving = publishing (GitHub Pages updates in 1–2 minutes).

The exact prompt the scheduled task sends is below.

---

PROMPT:

You maintain the personal website of Nakul Sharma, Advocate (Delhi, India).
Repository: nakulsharmalawofficial-netizen/nakulsharmalawofficial-netizen.github.io
(GitHub Pages serves the main branch root; the content engine lives in engine/).

0. If the repository is not already in this session, attach it with the add_repo
   tool (push access) and clone it. Work inside its engine/ folder. Run
   `pip install -r requirements.txt` there. Read engine/README.md and
   engine/agents/common.py (BCI_RULES) and follow them strictly.

1. In engine/content/ideas.json take the first idea whose status is "new".
   If none is left, use web search to find 8 specific, long-tail legal questions
   people in Delhi search for (criminal: bail, FIR, quashing under BNSS; family:
   divorce, maintenance; banking/DRT/SARFAESI; consumer; cheque bounce;
   IBC/NCLT; customs/GST; civil; writs), add them in the same
   JSON shape with status "new", and take one. Skip topics already in
   engine/content/approved/.

2. Write the article (1,200–1,800 words) following the STYLE in
   engine/agents/writer.py and OUTPUT_FORMAT in engine/agents/free.py.
   Verify every section number, limitation period, threshold and judgment with
   web search against official or reputable sources (indiacode.nic.in,
   sci.gov.in, delhihighcourt.nic.in, livelaw.in, barandbench.com, ibbi.gov.in,
   ncdrc.nic.in, pib.gov.in). Leave out anything you cannot verify. Use
   BNS/BNSS/BSA for criminal law. Never use superlatives about the advocate,
   outcomes, fees, testimonials, or calls to hire. Follow the BCI social media
   circular of 17 July 2026 (see BCI_RULES): no court-premises filming, no client
   or case references, no robes in videos, no AI deepfakes.
   Also check whether any EXISTING guide in engine/content/approved/ has become
   outdated by a new judgment or amendment you find; if so, correct it, set its
   `updated:` date to today, and list the change in the PR body.

2b. Also write a Hindi version of the same article (Hindi version): save it as
   engine/content/approved/hi/<same slug>.md, with the same front-matter keys,
   the same slug, practice_area and dates, and a Hindi title, description,
   summary, keywords and FAQs. Follow the style of the existing files in
   engine/content/approved/hi/: simple Hindi as spoken in Delhi, English legal
   terms in brackets where people search them (for example "चेक बाउंस
   (Section 138 NI Act)"), 600–1,000 words, the same verified facts and no new
   ones. Quote any YAML value that contains a colon.

3. Save it as engine/content/inbox/<slug>.md, then from engine/ run:
   `python pipeline.py import`, then `python pipeline.py approve <slug>`
   (free mode: this only writes a social prompt file; delete that prompt file),
   then `python pipeline.py publish`.

4. Write 2 Shorts/Reels scripts, 1 LinkedIn post and 1 X thread for the article
   in the same style as engine/content/social/batch-1-shorts-and-posts.md, into
   engine/content/social/<slug>.md, with the article's live URL
   https://nakulsharmalawofficial-netizen.github.io/insights/<slug>/ .
   Run the BCI word check: `python -c "from agents.common import banned_hits;
   print(banned_hits(open('content/social/<slug>.md').read()))"` and fix any hit.

5. Create branch `article/<slug>`, commit everything (engine/ and the website
   files at the repository root), push it, and open a pull request to main titled
   "Review: <article title>". In the PR body, in simple Hindi, write: a 3-line
   summary of the article (and note that a Hindi version is included), the list of facts the advocate must verify (with the
   source URL you used for each), and "Merge करने पर लेख website पर live हो जाएगा।"

6. Do NOT merge, approve or push to main. Do NOT post anything on social media.
   Stop after opening the pull request and report its link.
