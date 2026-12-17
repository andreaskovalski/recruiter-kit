"""Retention: delete candidate data older than N days (GDPR / RODO storage limitation).

Removes candidates/<id>/ and the raw files in candidates/inbox/ older than N days, and trims old rows of
state/mail_watch.md. Dry run by default; --yes works only at a terminal with a typed confirmation, so the
user deletes, never the agent. Candidates listed in state/keep.txt (one id per line, e.g. consent to future
recruitment) are kept.

Usage: python scripts/purge.py --days 180          # show what would be deleted
       python scripts/purge.py --days 180 --yes    # delete
"""
import argparse
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, required=True)
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    if a.yes and not sys.stdin.isatty():
        sys.exit("Deleting needs the user at a terminal: run it yourself, e.g. in Claude Code type "
                 "! python scripts/purge.py --days N --yes")
    if a.yes and input(f"Delete candidate data older than {a.days} days? Type DELETE: ").strip() != "DELETE":
        sys.exit("cancelled")
    cutoff = time.time() - a.days * 86400
    keep_file = ROOT / "state" / "keep.txt"
    keep = set(keep_file.read_text(encoding="utf-8").split()) if keep_file.exists() else set()
    targets = [p for p in (ROOT / "candidates").glob("c*") if p.is_dir() and p.name not in keep
               and p.stat().st_mtime < cutoff]
    targets += [p for p in (ROOT / "candidates" / "inbox").iterdir()
                if p.name != ".keep" and p.stat().st_mtime < cutoff] if (ROOT / "candidates" / "inbox").exists() else []
    for p in targets:
        print(("delete " if a.yes else "would delete ") + str(p.relative_to(ROOT)))
        if a.yes:
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    log = ROOT / "state" / "mail_watch.md"
    if a.yes and log.exists():  # rows start with "| YYYY-MM-DD"
        lines = log.read_text(encoding="utf-8").split("\n")
        limit = time.strftime("%Y-%m-%d", time.localtime(cutoff))
        lines = lines[:6] + [l for l in lines[6:] if not (l.startswith("| 20") and l[2:12] < limit)]
        log.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(targets)} item(s) {'deleted' if a.yes else 'would be deleted (add --yes after the user agrees)'}")


if __name__ == "__main__":
    main()
