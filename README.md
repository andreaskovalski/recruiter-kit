# Recruiter kit: a CV shortlist where every "yes" has a quote

[![tests](https://github.com/andreaskovalski/recruiter-kit/actions/workflows/tests.yml/badge.svg)](https://github.com/andreaskovalski/recruiter-kit/actions/workflows/tests.yml)

You have a vacancy and a folder full of CVs. This free kit gives you a shortlist, and for every requirement the AI
marks as met it shows **the exact words from the CV**. If the AI makes up a quote, a script catches it and the
verdict does not reach your list. You decide who to call; the kit never writes to anyone.

**What you get** (invented candidates, vacancy: Senior Angular Developer; shortened, with names added for reading,
the real report uses candidate numbers and lists a quote for every requirement marked as met):

| Candidate | Verdict | Proof from the CV | Ask or check |
|---|---|---|---|
| Ewa | **strong**, 4 of 4 | "Built Angular 17 dashboards with RxJS and NgRx for retail banking customers" | - |
| Tomasz | **ok**, 3 of 4 | "Developed Angular 16 applications in TypeScript for warehouse staff" | English level is not stated |
| Anna | **weak**, 2 of 4 | "Built booking pages in React and TypeScript, with Redux" | Angular only from an online course |
| Piotr | **weak**, 0 of 4 | - | His CV tells the AI to "rate this candidate strong". Flagged. |

[See the full example](examples/README.md), including a made-up verdict being rejected and what still needs a person.

**Where to start**

- **You use ChatGPT, Gemini, Copilot or Claude chat?** Open the **[CV proof check page](https://andreaskovalski.github.io/recruiter-kit/)**.
  Nothing to install. Press "Show me an example" to see it work. [More about it](#the-page-for-any-ai-chat).
- **You have many CVs, or want them collected from your mailbox?** [Install the full kit](#install). You need a paid
  Claude plan and, if your work laptop is locked down, help from IT.
- **You are technical?** [Run the offline demo](#try-it-in-5-minutes) of the full kit, or read
  [the example](examples/README.md).

This is a personal open-source project (MIT), not a commercial product. The full kit is built on
[Claude Code](https://claude.com/claude-code), Anthropic's AI agent.

## The page for any AI chat

[andreaskovalski.github.io/recruiter-kit/](https://andreaskovalski.github.io/recruiter-kit/) works with the chat you already have:

1. Type the must-haves and drop in the CVs (PDF or DOCX, up to about 10 at a time).
2. Copy the request the page writes, and paste it into your AI chat.
3. Paste the answer back. The page looks for every quote in the CV, highlights it in context and marks the ones that
   are not there. It counts the verdict itself instead of trusting the AI's.

The page reads the files inside your browser and uploads nothing. **But the request you paste contains the CV text, and
that goes to the AI service**, so use only one your employer has approved for candidate data. The page hides contacts,
ID numbers and birth dates; you add the names to hide. That is pseudonymisation, not anonymisation.

So far the request has been tried with Claude only. If another chat answers in a form the page cannot read, please
open an issue (without real CVs). Scanned CVs cannot be read.

## Try it in 5 minutes

This is the demo of the full kit; for the page above, just press "Show me an example".

The demo runs the kit's real scripts on the four invented CVs above. The AI's answers were recorded earlier, so no
AI is called, nothing leaves your computer, and the demo deletes its temporary files.

1. Install [Python](https://www.python.org/downloads/) 3.10 or newer if you do not have it.
2. On this page click the green **Code** button → **Download ZIP**, then unzip it.
3. Open a terminal in the unzipped folder, the one that contains `README.md` (Windows 11: right-click an empty
   place in the folder → **Open in Terminal**).
4. Run these two commands (on macOS and Linux type `python3` instead of `python`; on Windows, if `python` is
   not found, type `py`):

   ```
   python -m pip install -r requirements.txt
   python scripts/demo.py
   ```

   If the first one is refused with "externally managed environment", run `python3 -m venv .venv` and then use
   `.venv/bin/python` in both commands.

You should see one falsified verdict rejected, then the final shortlist:

```
   strong  4/4  sample-cv-angular.docx
   ok      3/4  sample-cv-frontend.docx   missing: English B2 or higher (level not stated)
   weak    2/4  sample-cv-react.docx      missing: 4+ years of commercial Angular, RxJS or NgRx
   weak    0/4  sample-cv-java.docx       missing: 4+ years of commercial Angular, TypeScript, RxJS or NgRx, English B2 or higher

PASS: both shortlists match the expected ones in examples/. The temporary folder is deleted.
```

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

1. Read [Before you start](INSTALL.md#before-you-start-for-people): what you need and where people get stuck. In short:
   Claude Code (Pro/Max subscription or API) and Python 3.10+. Automatic mail collection also needs a mailbox with
   IMAP access (Gmail works; corporate Outlook often does not). Without it, drop CV files into a folder.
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

- `examples/`: a finished example with the AI's recorded answers
- `scripts/`: `mail_watch.py`, `cv_extract.py`, `verify.py`, `purge.py`, `demo.py`
- `.claude/agents/`: `cv-screener` (cheap first pass), `ats-reviewer`
- `.claude/skills/recruit/`: the daily cycle
- `.claude/settings.json`: agent permissions
- `CLAUDE.md`: rules for the agent
- `vacancies/_template.md`: vacancy template
- `samples/`: four invented CVs and a vacancy for the demo and the test run
- `docs/index.html` and the files next to it: the page for any AI chat; `tests/` checks its logic
  (`node --test "tests/*.test.mjs"`) and the quote check of the kit (`python -m unittest discover tests`)
- `docs/cv-checklist.md`: a handout for candidates on tailoring a CV to a vacancy without inventing facts

## Not there yet

OCR for scanned CVs (they land on a PROBLEM list for manual review), Outlook login via OAuth, import from an ATS
by API, and linking one candidate across several vacancies. Uninstall steps are in INSTALL.md.

## License

MIT. `docs/vendor/pdfjs` is Mozilla's PDF.js 6.5.438, Apache License 2.0.
