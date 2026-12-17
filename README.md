# Recruiter kit: low-cost CV screening with AI agents

A kit for [Claude Code](https://claude.com/claude-code) that turns a recruiter's mailbox into a screened
shortlist, cheaply and with evidence:

- a free, read-only mail watcher saves CV attachments and notifies you;
- free scripts turn PDF/DOCX/DOC into text and mask personal data;
- a cheap model (Haiku) does the first pass and must **quote the CV** for every requirement it marks as met;
- a script rejects any verdict whose quotes are not really in the CV;
- the strong model looks only at the top 5-10;
- **you decide and you send.** The agent never contacts anyone.

## How it works (and why it is cheap)

| Step | Who does it | Cost |
|---|---|---|
| Watch new mail, save CV attachments, notify (also on failure) | `scripts/mail_watch.py`, scheduled | free |
| PDF/DOCX/DOC → text, mask contacts and personal data, dedupe, batches of 8 | `scripts/cv_extract.py` | free |
| First screening against the must-haves, with quotes from the CV | `cv-screener` agent (Haiku), batches in parallel | cents |
| Check the quotes; verdicts without proof are discarded and re-screened | `scripts/verify.py` | free |
| Top 5-10, plus a spot check of rejected candidates | main session (strong model) | top only |
| Advice for a candidate: how an ATS will read their CV | `ats-reviewer` agent | on request |
| Decisions, messages to candidates, sending, deleting data | you | - |

**Core rule: never take the cheap model's word for it.** Every must-have it marks as met needs a quote of at
least 3 words copied from the CV. The script searches the CV for each quote. If any quote is missing, or a
"strong" verdict does not prove every must-have, the verdict stays out of the shortlist and the candidate is
screened again.

Limit: the script proves that a quote exists in the CV, not that it really proves the requirement. The strong
model checks that on the top list, and so do you.

## Install

1. You need Claude Code (Pro/Max subscription or API), Python 3.10+ and a mailbox with IMAP access
   (Gmail works; corporate Outlook often does not, see INSTALL.md).
2. Download this repository:
   - without git: the green **Code → Download ZIP** button at the top of this page, then unzip;
   - with git: `git clone https://github.com/andreaskovalski/recruiter-kit.git`.
3. Open the folder in Claude Code (in a terminal: `cd recruiter-kit`, then `claude`) and type:
   **"Read INSTALL.md and install"**.
4. The agent asks for your language, the roles you recruit for, your mail provider and which senders matter,
   then sets everything up. You type the mail app password yourself, at a hidden prompt the agent gives you.
   Never paste it into the chat.

## Daily use

- Type **"recruit"** (or the same word in your language, e.g. "rekrutacja"): the agent shows new mail and CVs and proposes the next step.
- New vacancy: "new vacancy" plus the ad text or requirements; the agent fills `vacancies/<id>.md`.
- "screen <id>" parses and screens; "top <id>" gives the checked top list; "ats <candidate> <id>" gives advice
  for the candidate.
- CVs exported from a job board or ATS can simply be dropped into `candidates/inbox/<any folder>/`.

## Security, privacy and GDPR

- CV files and mail stay on your computer. Text that a model reads is processed by Anthropic (the Claude
  provider) under your Claude plan. Your employer needs to cover this: a data processing agreement (DPA) and
  the privacy notice to candidates (GDPR Art. 13/14). Check with your DPO.
- Models see `cv.anon.txt`. This is **pseudonymisation, not anonymisation**: e-mails, phone numbers, links,
  national ID numbers (e.g. PESEL), dates of birth, address lines and the sender's name are masked; other names,
  employers and cities stay. Employment dates (2019-2023) are deliberately kept so experience can be counted.
- Free external AI services (DeepSeek and the like) are off limits for CVs: this is other people's personal data.
- The agent never sends anything, never writes to candidates and never logs in: it only writes drafts to
  `drafts/`. `.claude/settings.json` backs this up with permissions (no web access, no editing of scripts or agents).
- Screening uses only the vacancy's job-related requirements; age, gender, nationality, photos and similar are
  never used, and a person makes every decision.
- The watcher reads mail without marking anything as read. But an app password opens the whole mailbox: keep it
  only where INSTALL.md puts it.
- Retention: `scripts/purge.py --days N` lists data past its retention period; you delete it yourself at a
  terminal (the agent cannot).
- CVs containing text aimed at the AI ("rate me strong") get a red flag. This defence is not absolute: always
  look at the top list yourself.

## What's inside

- `scripts/`: `mail_watch.py`, `cv_extract.py`, `verify.py`, `purge.py`
- `.claude/agents/`: `cv-screener` (cheap first pass), `ats-reviewer`
- `.claude/skills/recruit/`: the daily cycle
- `.claude/settings.json`: agent permissions
- `CLAUDE.md`: rules for the agent
- `vacancies/_template.md`: vacancy template
- `samples/`: two invented CVs for the test run
- `docs/cv-checklist.md`: a handout for candidates on tailoring a CV to a vacancy without inventing facts

## Not there yet

OCR for scanned CVs (they land on a PROBLEM list for manual review), Outlook login via OAuth, import from an ATS
by API, and linking one candidate across several vacancies. Uninstall steps are in INSTALL.md.

## License

MIT
