---
name: recruit
description: Recruiter's daily cycle for one vacancy - collect CVs, parse them free, screen cheaply with cv-screener, verify quotes, pick a checked top list, draft candidate messages. Use when the user writes "recruit" or "rekrutacja" (or the same word in the user's chat language) or names a step ("collect", "screen <vacancy>", "top <vacancy>", "ats <candidate> <vacancy>", "message <candidate>").
---

# Recruit: one cycle per vacancy, cheap first, human decides

Rules in CLAUDE.md win over anything here. Talk to the user in the language set in CLAUDE.md.
`PY` below = the Python path recorded in CLAUDE.md ("Owner settings"), e.g. `.venv/bin/python`.

## Cost tiers (why this is cheap)
1. **Scripts, free:** mail watching, saving attachments, PDF/DOCX to text, masking, batching, quote checking.
2. **Cheap model (cv-screener, Haiku):** first pass over many CVs in parallel batches of 8.
3. **You (main session, strong model):** only the top 5-10, the final judgement, texts sent in the user's name.
4. **The user:** decides, contacts candidates, sends everything, deletes data.
Do not read whole batches or many CVs yourself; read only the files of candidates you must judge.

## Steps (each is a separate, confirmable move)
**Start.** Read `state/mail_watch.status.json` and the top 20 lines of `state/mail_watch.md`; list `vacancies/`.
If status has `last_error` newer than `last_ok`, say so first (the watcher is broken). Then at most 5 lines:
new mail and CV files, open vacancies, what you propose now.

**Collect.** The scheduled `scripts/mail_watch.py` saves CV attachments to `candidates/inbox/`. The user may
also drop files there (any subfolder), e.g. exports from job boards or an ATS.

**Parse.** `PY scripts/cv_extract.py --batch <vacancy-id>`. Report parsed count and the PROBLEM list
(scans, .doc without LibreOffice, encrypted files): those need a human; never guess their content.

**Screen.** For each `state/batches/<vacancy-id>-NN.txt` start one `cv-screener` agent, all in one message so
they run in parallel: "Vacancy: vacancies/<id>.md. Batch: state/batches/<id>-NN.txt.
Output: state/verdicts/<id>-NN.jsonl." Then `PY scripts/verify.py <vacancy-id>`.
Rejected verdicts are re-screened by running Parse + Screen again. If a candidate is rejected twice, read
that one CV yourself instead of a third cheap pass.

**Top (you).** From `state/shortlist-<vacancy-id>.md` take strong and the best ok (5-10). For each, read its
`cv.anon.txt` and check the must-haves yourself: quote, years, seniority, location, language, red flags.
Also open 3 random "weak" ones briefly: wrongly rejected candidates are the costliest error.
Show a table: candidate | verdict | why | risk | question for the call. Say how many cheap verdicts you changed.

**ATS advice.** On request: `ats-reviewer` with the vacancy file and `candidates/<id>`.

**Message.** Only for candidates the user picked: a short message in the candidate's language, written by you,
facts only from the vacancy and the CV. Save in `drafts/`. The user sends it; you never do.

**Close.** Update `state/pipeline.md` (candidate | vacancy | stage | next step | date) and say what is next.
Monthly: `PY scripts/purge.py --days <retention>` (dry run) and show the list; the user deletes herself or himself.

## Never
Send mail or messages, contact candidates, submit forms, log in anywhere, delete files, or pass CV text to any
model outside this Claude Code session (no free external APIs) unless CLAUDE.md explicitly allows it.
