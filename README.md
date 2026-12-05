# Nakul Sharma, Advocate — website

Live: https://nakulsharmalawofficial-netizen.github.io

- The repository root holds the published website (served by GitHub Pages from `main`).
- `engine/` holds the content system: articles, BCI checks, SEO, social scripts
  and the automatic-task prompt. See `engine/README.md` (Hindi).

**How new articles arrive:** a Claude Code scheduled task (Mon/Wed/Fri) opens a
pull request titled "Review: …". Read it, verify the listed facts, and **merge**
to publish. Close the pull request to reject.
