"""Free CV parser: candidates/inbox/**/*.pdf|docx|doc|rtf|odt -> candidates/<id>/cv.txt + cv.anon.txt, then batches.

No model is used. cv.anon.txt is PSEUDONYMISED, not anonymous: e-mails, phones, links, PESEL-like numbers,
dates of birth, street-address lines and the sender's name (from the mail) are masked; other names, employers
and places stay. Only cv.anon.txt goes to the screening model.
Candidate id = hash of the file bytes, so the same file sent twice is one candidate.
.doc/.rtf/.odt are converted with LibreOffice (soffice) when it is installed; otherwise listed as PROBLEM.

Usage:
  python scripts/cv_extract.py                      # parse new files in candidates/inbox (any depth)
  python scripts/cv_extract.py --batch <vacancy-id> # also write screening batches for vacancies/<vacancy-id>.md
  python scripts/cv_extract.py --problems           # list CVs that need a human (scans, unreadable files)
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "candidates" / "inbox"
CANDS = ROOT / "candidates"
BATCHES = ROOT / "state" / "batches"
VERDICTS = ROOT / "state" / "verdicts"
BATCH_SIZE = 8
EXTS = (".pdf", ".docx", ".doc", ".rtf", ".odt")
MAX_MB = 20
VACANCY_ID = re.compile(r"^[a-z0-9][a-z0-9_]*(?:-[a-z0-9_]+)*$")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
LINK = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github|gitlab|facebook|instagram|t)\.(?:com|me)/\S+", re.I)
NUMBERISH = re.compile(r"\+?\d[\d ()./-]{7,}\d")
DATE_LIKE = re.compile(r"\b(?:19|20)\d\d\b\s*[-–—/.]\s*(?:\b(?:19|20)\d\d\b|now|present|obecnie)"
                       r"|\b\d{1,2}[./-](?:19|20)\d\d\b|\b(?:19|20)\d\d[./-]\d{1,2}\b", re.I)
# Cyrillic terms are written as escapes: Russian/Ukrainian "date of birth" and "address".
RU_UA_DOB = "\u0434\u0430\u0442\u0430 (?:\u0440\u043e\u0436\u0434\u0435\u043d\u0438\u044f|\u043d\u0430\u0440\u043e\u0434\u0436\u0435\u043d\u043d\u044f)"
RU_UA_ADDRESS = "\u0430\u0434\u0440\u0435\u0441\u0430?"
DOB = re.compile(rf"(date of birth|birth ?date|born|data urodzenia|urodzon\w*|geburtsdatum|{RU_UA_DOB})"
                 r"\s*[:\-]?\s*[^\n]{0,30}", re.I)
ADDRESS = re.compile(rf"^.*(?:\b(?:ulica|aleja|street|address|adres|{RU_UA_ADDRESS})\b|\b(?:ul|al|os|str)\.).*$",
                     re.I | re.M)


def mask_number(m):
    s = m.group(0)
    digits = sum(c.isdigit() for c in s)
    if s.startswith("+") and digits >= 9:
        return "[phone]"
    if DATE_LIKE.search(s) or digits < 9 or digits > 15:
        return s  # year ranges, month.year dates, short numbers stay readable for the screener
    return "[number]"  # phone, PESEL, ID or account number


def anonymise(text, names=()):
    text = EMAIL.sub("[email]", text)
    text = LINK.sub("[link]", text)
    text = DOB.sub(lambda m: m.group(1) + ": [date of birth]", text)
    text = ADDRESS.sub("[address line]", text)
    text = NUMBERISH.sub(mask_number, text)
    for n in names:
        text = re.sub(rf"\b{re.escape(n)}\b", "[name]", text, flags=re.I)
    return text


def sender_names(meta):
    """Name parts from the mail sender, e.g. 'Jan Kowalski <jan@x.pl>' -> ['Jan', 'Kowalski']."""
    sender = str(meta.get("from", "")).split("<")[0]
    return [w for w in re.findall(r"[^\W\d_]{3,}", sender) if w.lower() not in ("noreply", "reply", "mail", "jobs")]


def pdf_text(path):
    if shutil.which("pdftotext"):  # poppler: best reading order, free
        out = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, timeout=60)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.decode("utf-8", "ignore")
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        raise ValueError("encrypted PDF")
    return "\n".join(page.extract_text() or "" for page in reader.pages[:10])


def docx_text(path):
    import docx  # python-docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(str(path))
    parts = []
    for section in d.sections:  # contact data often sits in headers
        parts += [p.text for p in section.header.paragraphs]
    for child in d.element.body.iterchildren():  # body in reading order, tables in place
        if child.tag.endswith("}p"):
            parts.append(Paragraph(child, d).text)
        elif child.tag.endswith("}tbl"):
            for row in Table(child, d).rows:
                cells = []
                for c in row.cells:
                    if not cells or c.text != cells[-1]:  # merged cells repeat
                        cells.append(c.text)
                parts.append(" | ".join(cells))
    boxes = d.element.body.xpath(".//w:txbxContent//w:t")  # text boxes
    if boxes:
        parts.append(" ".join(t.text or "" for t in boxes))
    for section in d.sections:
        parts += [p.text for p in section.footer.paragraphs]
    return "\n".join(parts)


def convert_with_soffice(path):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise ValueError(f"{path.suffix} needs LibreOffice (soffice) to convert; not installed")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([soffice, "--headless", "--convert-to", "docx", "--outdir", tmp, str(path)],
                       capture_output=True, timeout=120)
        out = next(Path(tmp).glob("*.docx"), None)
        if not out:
            raise ValueError("LibreOffice conversion failed")
        return docx_text(out)


def extract(path):
    if path.stat().st_size > MAX_MB * 1024 * 1024:
        raise ValueError(f"file larger than {MAX_MB} MB")
    ext = path.suffix.lower()
    if ext == ".pdf":
        text = pdf_text(path)
    elif ext == ".docx":
        text = docx_text(path)
    else:
        text = convert_with_soffice(path)
    return unicodedata.normalize("NFKC", text)  # ligatures (ﬁ) and odd spaces


def parse_inbox():
    done = 0
    for f in sorted(p for p in INBOX.rglob("*") if p.is_file() and p.suffix.lower() in EXTS):
        cid = "c" + hashlib.sha1(f.read_bytes()).hexdigest()[:10]
        target = CANDS / cid
        if target.exists():
            continue  # same file already parsed (also when sent twice)
        meta_path = f.parent / "mail.json"
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        except ValueError:
            meta = {}
        info = {"id": cid, "file": f.name, "inbox_path": str(f.relative_to(ROOT)), "source": meta}
        try:
            text = extract(f)
        except Exception as e:
            text, info["problem"] = "", f"cannot read: {type(e).__name__}: {e}"
        if not info.get("problem") and len(text.strip()) < 200:
            info["problem"] = "little or no text: scanned image? read by hand or OCR"
        target.mkdir(parents=True)
        shutil.copy2(f, target / f.name)
        info["chars"] = len(text)
        (target / "cv.txt").write_text(text, encoding="utf-8")
        (target / "cv.anon.txt").write_text(anonymise(text, sender_names(meta)), encoding="utf-8")
        (target / "meta.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
        done += 1
        print(f"{cid}: {len(text)} chars" + (f"  PROBLEM: {info['problem']}" if "problem" in info else ""))
    print(f"parsed {done} new CV file(s)")


def meta_of(folder):
    try:
        return json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"problem": "meta.json missing or broken"}


def list_problems():
    rows = [(p.parent.name, meta_of(p.parent)) for p in sorted(CANDS.glob("c*/meta.json"))]
    rows = [(cid, m) for cid, m in rows if m.get("problem")]
    for cid, m in rows:
        print(f"{cid}  {m.get('file', '?')}  {m['problem']}")
    print(f"{len(rows)} CV(s) need a human")


def write_batches(vacancy):
    if not VACANCY_ID.match(vacancy):
        raise SystemExit("vacancy id: lower-case letters, digits, _ and single hyphens, e.g. angular-senior")
    if not (ROOT / "vacancies" / f"{vacancy}.md").exists():
        raise SystemExit(f"vacancies/{vacancy}.md not found")
    done = set()
    for vfile in VERDICTS.glob(f"{vacancy}-[0-9][0-9].jsonl"):
        for line in vfile.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["id"])
            except (ValueError, KeyError, TypeError):
                pass
    recheck = ROOT / "state" / f"recheck-{vacancy}.txt"
    if recheck.exists():  # verdicts verify.py rejected: screen again
        done -= set(recheck.read_text(encoding="utf-8").split())
    todo = [p.parent for p in sorted(CANDS.glob("c*/cv.anon.txt"))
            if p.parent.name not in done and not meta_of(p.parent).get("problem")]
    BATCHES.mkdir(parents=True, exist_ok=True)
    for old in BATCHES.glob(f"{vacancy}-[0-9][0-9].txt"):
        old.unlink()
    start = 1 + max((int(f.stem[-2:]) for f in VERDICTS.glob(f"{vacancy}-[0-9][0-9].jsonl")), default=0)
    for i in range(0, len(todo), BATCH_SIZE):
        name = BATCHES / f"{vacancy}-{start + i // BATCH_SIZE:02d}.txt"
        name.write_text("\n".join(str(p.relative_to(ROOT)).replace("\\", "/") for p in todo[i:i + BATCH_SIZE]) + "\n",
                        encoding="utf-8")
        print(str(name.relative_to(ROOT)).replace("\\", "/"))
    print(f"{len(todo)} candidate(s) to screen for {vacancy}")
    list_problems()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", metavar="VACANCY_ID")
    ap.add_argument("--problems", action="store_true")
    a = ap.parse_args()
    if a.problems:
        list_problems()
    else:
        parse_inbox()
        if a.batch:
            write_batches(a.batch)
