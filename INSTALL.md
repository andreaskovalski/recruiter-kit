# INSTALL

## Before you start (for people)

You do not follow the technical steps below yourself: Claude Code reads them and does the work, asking before it
changes your system. Your part is to have these ready:

| You need | Good to know |
|---|---|
| Permission to install programs | On a company laptop ask IT first. This is the most likely place to get stuck. |
| Your employer's OK to process CVs with Claude | See "Security, privacy and GDPR" in README.md. Until you have it, use only the invented samples. |
| Claude Code and a paid Claude plan (Pro, Max) or API access | Official guide: https://code.claude.com/docs/en/setup |
| Python 3.10 or newer | https://www.python.org/downloads/. Claude can check whether you already have it. |
| Optional: a Gmail or other mailbox that allows IMAP | Only for collecting CVs automatically. |

**Company Outlook / Microsoft 365?** Mail collection will most likely not work. Say "skip the mail setup" and put CV
files into `candidates/inbox/` yourself. Everything else works the same.

**Then:** open the unzipped folder (the one that contains this file) in Claude Code and type
"Read INSTALL.md and install". Claude Code may ask whether you trust the folder and may ask permission for commands;
read each question, and if one is unclear, ask Claude what it means before you agree.

**The one step you do by hand** is typing the mail app password in your own terminal. Never paste it into the chat.

**How long it takes** depends mostly on your laptop's permissions and the mail setup. Without mail it is much shorter,
and you can add mail later.

**It worked if** the demo ends with PASS and Claude shows you a shortlist of the four invented candidates (it skips
that last test if real CVs have already arrived).

---

## Steps (instructions for the AI agent)

The user said something like "read INSTALL.md and install". Do these steps in order, in the user's language.
Ask before anything that changes the system (scheduled task, environment variables, installing software).
Never ask for, print or store a password yourself: the user enters secrets in their own terminal.

1. **Check tools.** Detect the OS. Check Python 3.10+ (`python --version`, `python3 --version`, on Windows also `py -3 --version`).
   Optional but recommended, ask before installing:
   - `pdftotext` (better PDF text): Windows `winget install oschwartz10612.Poppler` (or `choco install poppler`),
     macOS `brew install poppler`, Linux `sudo apt install poppler-utils`.
   - LibreOffice (to read .doc/.rtf/.odt CVs, common in Poland): Windows `winget install TheDocumentFoundation.LibreOffice`,
     macOS `brew install --cask libreoffice`, Linux `sudo apt install libreoffice-writer`.
2. **Python env.** In this folder: `python -m venv .venv`, then `<PY> -m pip install -r requirements.txt`, where
   `<PY>` is `.venv\Scripts\python.exe` (Windows) or `.venv/bin/python` (macOS/Linux). Use `<PY>` for every script.
   Check: `<PY> scripts/demo.py` must end with PASS (invented CVs, temporary folder, no model, no mail).
3. **Interview the user** (one message, short), then fill the "Owner settings" block of CLAUDE.md, including
   OS and `<PY>`:
   - chat language; agency or in-house; which roles they recruit for;
   - mail provider (Gmail / Outlook / other IMAP) and check interval (default 10 min);
   - which sender addresses or domains are candidates / job boards / noise (become `sender_rules`; rules
     match the e-mail address only);
   - how long candidate data may be kept (retention days; ask the employer's policy, e.g. 180);
   - whether the employer allows CV text in external AI services (default and recommended: no).
   If the user has no IMAP mailbox or wants to skip mail: skip steps 4-7, write "none, files are dropped into
   candidates/inbox" as the mail provider, and go to step 8.
4. **Config.** Copy `config/settings.example.json` to `config/settings.json` and apply the sender rules.
   - Gmail: keep `imap_host` `imap.gmail.com`. IMAP must be on (Gmail settings → Forwarding and POP/IMAP).
   - Outlook / Microsoft 365: Microsoft has turned off password (basic) login for IMAP in most tenants; this
     script cannot do OAuth. Tell the user and stop this step unless their admin confirms IMAP with an app password.
   - Other IMAP: set `imap_host` and `imap_port` (SSL, usually 993) from the provider's help page.
5. **Mail secret.** The account needs 2-step verification; then the user creates an app password
   (Google Account → Security → 2-Step Verification → App passwords). Note for the user: an app password opens
   the whole mailbox (the script only reads; keep it private). The user runs this in their own terminal (the
   password is typed at a hidden prompt, not into chat and not into shell history):
   - Windows (PowerShell):
     ```
     [Environment]::SetEnvironmentVariable('MAIL_USER', (Read-Host 'Mail address'), 'User')
     $s = Read-Host 'App password' -AsSecureString
     [Environment]::SetEnvironmentVariable('MAIL_APP_PASSWORD', [Net.NetworkCredential]::new('', $s).Password, 'User')
     ```
   - macOS / Linux (creates `~/.mailenv`, readable only by the user; the script reads it itself):
     ```
     read -p 'Mail address: ' U; read -s -p 'App password: ' P; echo
     umask 077; printf 'MAIL_USER=%s\nMAIL_APP_PASSWORD=%s\n' "$U" "$P" > ~/.mailenv; unset P
     ```
6. **First run.** Run `<PY> scripts/mail_watch.py`. It must print "initialised at UID …" and create
   `state/mail_watch.status.json`. Then ask the user to mail themselves a PDF with "CV" in the subject, wait a
   minute, run it again: a notification appears and the file is in `candidates/inbox/`. If it fails, read
   `last_error` in the status file.
7. **Schedule** (ask first). Replace `<DIR>` with this folder's absolute path and `N` with the interval.
   - Windows (PowerShell):
     ```
     $a = New-ScheduledTaskAction -Execute "<DIR>\.venv\Scripts\pythonw.exe" -Argument '"<DIR>\scripts\mail_watch.py"' -WorkingDirectory "<DIR>"
     $t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes N)
     $s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew
     Register-ScheduledTask -TaskName "Recruiter Mail Watch" -Action $a -Trigger $t -Settings $s
     ```
   - macOS: write `~/Library/LaunchAgents/com.recruiter.mailwatch.plist` with ProgramArguments
     `[<DIR>/.venv/bin/python, <DIR>/scripts/mail_watch.py]`, WorkingDirectory `<DIR>`, StartInterval `N*60`
     (no secrets in the plist: the script reads `~/.mailenv`), then `launchctl load` it.
   - Linux: `crontab -e`, line `*/N * * * * cd <DIR> && .venv/bin/python scripts/mail_watch.py`.
8. **First vacancy.** Help the user fill `vacancies/<id>.md` from `_template.md` (must-haves provable from a CV;
   id lower-case with hyphens, e.g. `angular-senior`).
9. **Dry run**, invented CVs only. `--batch` takes every unscreened candidate, so first look for `candidates/c…`
   folders and files in `candidates/inbox/`. If only the step 6 test file is there, have the user delete it and its
   folder; if real CVs are there, skip this step (the demo in step 2 already passed). Copy `samples/vacancy-angular-senior.md` to `vacancies/sample-angular.md` and `samples/*.docx` into
   `candidates/inbox/samples/` (if permissions block the copy, ask the user to do it by hand). Run `<PY> scripts/cv_extract.py --batch sample-angular`, one `cv-screener` batch, then
   `<PY> scripts/verify.py sample-angular`; show the shortlist next to `examples/README.md` (wording may differ; Ewa
   should be on top). Then, with the user's OK, have them delete the four sample candidates (`candidates/c…` folders
   whose meta.json names a `sample-cv-…` file), `candidates/inbox/samples/` and `vacancies/sample-angular.md`.
10. **Tell the user how to use it** (5 lines): the word "recruit" (or its equivalent in their language) starts the cycle (skill `recruit`);
    what is automatic (mail, attachments); what they decide; nothing is ever sent by the agent; purge is theirs.

Done when: the demo passed, the watcher is scheduled (or declined), one vacancy exists, the dry run produced a shortlist.

## Uninstall
Windows: `Unregister-ScheduledTask -TaskName "Recruiter Mail Watch"`, remove the MAIL_* user variables.
macOS: `launchctl unload` the plist and delete it; delete `~/.mailenv`. Linux: remove the crontab line and `~/.mailenv`.
Revoke the app password in the Google account. Delete this folder (it holds candidate data).
