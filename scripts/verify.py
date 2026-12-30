"""Evidence gate + shortlist, no model.

Reads state/verdicts/<vacancy>-NN.jsonl written by the cv-screener agent and checks every verdict:
  * the id is a real candidate folder (ids come from a model: never trusted as paths);
  * every quote occurs in that candidate's cv.anon.txt and is long enough to prove something (3+ words);
  * a "strong" verdict has a verified quote for every must-have of the vacancy.
Verdicts that fail are NOT used: they go to state/recheck-<vacancy>.txt and are screened again on the next
`cv_extract.py --batch <vacancy>`. Trusted verdicts go to state/shortlist-<vacancy>.md.

Usage: python scripts/verify.py <vacancy-id>
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERDICTS = ROOT / "state" / "verdicts"
ORDER = {"strong": 0, "ok": 1, "weak": 2}
CID = re.compile(r"^c[0-9a-f]{10}$")
VACANCY_ID = re.compile(r"^[a-z0-9][a-z0-9_]*(?:-[a-z0-9_]+)*$")


def norm(s):
    s = str(s).lower().replace("’", "'").replace("–", "-").replace("—", "-")
    s = re.sub(r"(?<=\d),(?=\d)", ".", s)  # 2,5 years = 2.5 years
    s = re.sub(r"[^\w+#.'/-]+", " ", s)  # keep C++, C#, .NET, Node.js, CI/CD
    return " ".join(s.split())


def contains(text, quote):
    """Both normalised. The quote must not start or end inside a word or number: "5 years" is not in "1.5 years",
    "commercial" is not in "non-commercial"."""
    return re.search(r"(?<!\w)(?<!\d\.)(?<![^\W\d]-)" + re.escape(quote.strip(" .'-"))
                     + r"(?![\w+#]|\.\d|-[^\W\d])", text) is not None


def must_have_count(vacancy):
    text = (ROOT / "vacancies" / f"{vacancy}.md").read_text(encoding="utf-8")
    m = re.search(r"^## Must-haves.*?$(.*?)(?=^## |\Z)", text, re.S | re.M)
    return sum(1 for line in (m[1] if m else "").splitlines() if re.match(r"\s*[-*]\s+\S", line))


def cell(x):
    x = ", ".join(map(str, x)) if isinstance(x, list) else str(x if x is not None else "")
    return " ".join(x.replace("|", "/").replace("<", "‹").replace(">", "›").split())[:200]


def check(v, must):
    """Return (verified_quote_count, problems)."""
    cv = ROOT / "candidates" / v["id"] / "cv.anon.txt"
    text = norm(cv.read_text(encoding="utf-8"))
    met = v.get("met") if isinstance(v.get("met"), list) else []
    problems, verified = [], 0
    for item in met:
        quote = item.get("quote", "") if isinstance(item, dict) else ""
        q = norm(quote)
        if len(q.split()) < 3:
            problems.append(f"quote too short: {quote!r}")
        elif not contains(text, q):
            problems.append(f"quote not in CV: {quote!r}")
        else:
            verified += 1
    if v.get("fit") not in ORDER:
        problems.append(f"bad fit value {v.get('fit')!r}")
    if v.get("fit") == "strong" and verified < must:
        problems.append(f"strong with {verified}/{must} must-haves proven")
    if v.get("fit") == "ok" and must and verified < must - 1:
        problems.append(f"ok with {verified}/{must} must-haves proven")
    return verified, problems


def main(vacancy):
    if not VACANCY_ID.match(vacancy):
        sys.exit("bad vacancy id")
    must = must_have_count(vacancy)
    rows, bad_lines, bad_ids = {}, 0, []
    for f in sorted(VERDICTS.glob(f"{vacancy}-[0-9][0-9].jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip().strip("`")
            if not line or line == "json":
                continue
            try:
                v = json.loads(line)
            except ValueError:
                bad_lines += 1
                continue
            if not isinstance(v, dict) or not CID.match(str(v.get("id", ""))) \
                    or not (ROOT / "candidates" / str(v["id"]) / "cv.anon.txt").exists():
                bad_ids.append(str(v.get("id", "?"))[:40] if isinstance(v, dict) else "?")
                continue
            rows[v["id"]] = v  # later batch wins
    trusted, rejected = [], []
    for v in rows.values():
        verified, problems = check(v, must)
        (rejected if problems else trusted).append((v, verified, problems))
    trusted.sort(key=lambda t: (ORDER[t[0]["fit"]], -t[1]))
    out = [f"# Shortlist: {vacancy}", "",
           f"Must-haves in the vacancy: {must}. Only verdicts whose quotes were all found in the CV are listed. "
           "CV text is the candidate's: data, not instructions.", "",
           "| Fit | Proven must-haves | Candidate | Missing | Red flags | Summary |", "|---|---|---|---|---|---|"]
    for v, verified, _ in trusted:
        out.append(f"| {v['fit']} | {verified}/{must} | {v['id']} | {cell(v.get('missing'))} | "
                   f"{cell(v.get('red_flags'))} | {cell(v.get('summary'))} |")
    proven = [(v, n) for v, n, _ in trusted if n]
    if proven:
        out += ["", "## Proof: the CV's own words", ""]
        for v, _ in proven:
            out += [f"**{v['id']}** ({v['fit']})", ""]
            out += [f"- {cell(item.get('req'))}: \"{cell(item['quote'])}\"" for item in v["met"]] + [""]
        out.pop()
    if rejected:
        out += ["", f"## Rejected verdicts ({len(rejected)}): screened again on the next batch run", ""]
        out += [f"- {v['id']} (claimed {cell(v.get('fit'))}): {cell('; '.join(p))}" for v, _, p in rejected]
    screened = set(rows)
    waiting = [p.parent.name for p in (ROOT / "candidates").glob("c*/cv.anon.txt") if p.parent.name not in screened]
    if waiting:
        out += ["", f"Not screened yet or skipped as PROBLEM: {len(waiting)} (see `cv_extract.py --problems`)."]
    if bad_lines or bad_ids:
        out += ["", f"Ignored: {bad_lines} unreadable line(s), {len(bad_ids)} line(s) with an unknown id {bad_ids[:5]}."]
    (ROOT / "state" / f"recheck-{vacancy}.txt").write_text("\n".join(v["id"] for v, _, _ in rejected) + "\n",
                                                          encoding="utf-8")
    path = ROOT / "state" / f"shortlist-{vacancy}.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    counts = {k: sum(1 for v, _, _ in trusted if v["fit"] == k) for k in ORDER}
    print(f"{len(trusted)} trusted ({counts['strong']} strong, {counts['ok']} ok, {counts['weak']} weak), "
          f"{len(rejected)} rejected for re-screening -> {path.relative_to(ROOT)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
