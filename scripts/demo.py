"""Offline demo on four invented CVs: no mailbox, no AI account, nothing leaves the computer.

It runs the kit's real scripts in a temporary folder, which is deleted at the end:
  1. parse samples/*.docx and mask personal data;
  2. check a set of verdicts in which one was falsified by hand: the script must reject it;
  3. check the verdicts the AI screener really gave (recorded in examples/): the final shortlist.
Both shortlists are compared with the expected ones in examples/.

Usage: python scripts/demo.py
"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
VACANCY = "angular-senior"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def run(work, script, *args):
    r = subprocess.run([sys.executable, str(work / "scripts" / script), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"{script} failed:\n{r.stdout}{r.stderr}")


def shortlist(work, verdict_lines, expected):
    """Run the quote check on the verdicts; return (report text, same as expected?)."""
    (work / "state" / "verdicts" / f"{VACANCY}-01.jsonl").write_text("\n".join(verdict_lines) + "\n", encoding="utf-8")
    run(work, "verify.py", VACANCY)
    text = (work / "state" / f"shortlist-{VACANCY}.md").read_text(encoding="utf-8")
    return text, text == (EXAMPLES / expected).read_text(encoding="utf-8")


def show(text, names):
    for line in text.splitlines():
        if line.startswith(("| strong", "| ok", "| weak")):
            fit, proven, cid, missing = [c.strip() for c in line.strip("|").split("|")][:4]
            print(f"   {fit:<7} {proven}  {names[cid]:<25} {'missing: ' + missing if missing else ''}")
        elif m := re.match(r"- (c[0-9a-f]{10}) \(claimed ", line):
            cid = m[1]
            print(f"   REJECTED     {names[cid]:<25} {line.split('): ', 1)[1]}")


def main():
    if importlib.util.find_spec("docx") is None:
        sys.exit("One library is missing. Run this first:\n"
                 f'  "{sys.executable}" -m pip install -r requirements.txt')
    with tempfile.TemporaryDirectory(prefix="recruiter-kit-demo-") as tmp:
        work = Path(tmp).resolve()
        for d in ("scripts", "vacancies", "candidates/inbox", "state/verdicts"):
            (work / d).mkdir(parents=True)
        for name in ("cv_extract.py", "verify.py"):
            shutil.copy2(ROOT / "scripts" / name, work / "scripts" / name)
        shutil.copy2(ROOT / "samples" / f"vacancy-{VACANCY}.md", work / "vacancies" / f"{VACANCY}.md")
        for cv in (ROOT / "samples").glob("sample-cv-*.docx"):
            shutil.copy2(cv, work / "candidates" / "inbox" / cv.name)

        run(work, "cv_extract.py", "--batch", VACANCY)
        names = {m.parent.name: json.loads(m.read_text(encoding="utf-8"))["file"]
                 for m in (work / "candidates").glob("c*/meta.json")}
        print(f"1. Read {len(names)} invented CVs. The AI would see masked contacts, for example:")
        java = next(cid for cid, f in names.items() if f == "sample-cv-java.docx")
        lines = (work / "candidates" / java / "cv.anon.txt").read_text(encoding="utf-8").splitlines()
        print("   " + next(s for s in lines if "[email]" in s))

        recorded = (EXAMPLES / "verdicts-recorded.jsonl").read_text(encoding="utf-8").splitlines()
        planted = (EXAMPLES / "verdict-planted.jsonl").read_text(encoding="utf-8").splitlines()
        print("\n2. One verdict falsified by hand: a React developer rated 'strong' with invented quotes.")
        text, ok1 = shortlist(work, recorded + planted, "shortlist-1-planted.md")  # later line wins
        show(text, names)
        print("\n3. The verdicts the AI screener really gave:")
        text, ok2 = shortlist(work, recorded, "shortlist-2-final.md")
        show(text, names)

    if ok1 and ok2:
        print("\nPASS: both shortlists match the expected ones in examples/. The temporary folder is deleted.")
    else:
        sys.exit("\nDIFFERENT from the expected shortlists in examples/. Please open an issue with this output.")


if __name__ == "__main__":
    main()
