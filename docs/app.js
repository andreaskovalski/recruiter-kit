import { MIN_TEXT, buildPrompt, clean, evaluate, isRequest, lines, mask, parseAnswer, toTsv } from "./core.js";
import { readCv } from "./files.js";

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids); // strings become text nodes: CV and AI text is never treated as HTML
  return e;
};

let cvs = [];        // {id, name, text, problem}
let nextId = 1;      // never reset: an id must not mean two people
const session = Math.random().toString(36).slice(2, 5).toUpperCase(); // an answer from an old chat must not fit new CVs
let pending = 0;     // files still being read
let generation = 0;  // grows on clear: files read for the old list are dropped
let sent = null;     // what the last request contained: answers are checked against exactly this
let last = null;     // last result, for the table
let example = null;

const hidden = () => $("hide").value.split(/[,;\s]+/);
const usable = () => cvs.filter((c) => !c.problem);

function renderCvs() {
  const words = hidden();
  $("cv-list").replaceChildren(...cvs.map((cv) => {
    const remove = el("button", { type: "button", textContent: "Remove", ariaLabel: `Remove ${cv.name}` });
    remove.onclick = () => { cvs = cvs.filter((c) => c !== cv); changed(); };
    if (cv.problem) return el("li", {}, el("div", { className: "problem" }, `${cv.name}: ${cv.problem}`), remove);
    return el("li", {}, el("details", {}, el("summary", {}, cv.name),
      el("div", { className: "cv-text", tabIndex: 0 }, mask(cv.text, words))), remove);
  }));
}

function makeRequest() {
  const musts = lines($("musts").value), words = hidden();
  if (!musts.length || !usable().length) return null;
  const data = { title: $("title").value.trim(), notes: $("notes").value.trim(), musts,
    today: new Date().toISOString().slice(0, 10),
    cvs: usable().map((c) => ({ id: c.id, name: c.name, text: mask(c.text, words) })) };
  return { ...data, prompt: buildPrompt(data) };
}

/** Any edit makes the shown result out of date. */
function changed({ list = true } = {}) {
  if (list) renderCvs();
  $("prompt").value = makeRequest()?.prompt ?? "";
  $("copy-status").textContent = "";
  $("results").hidden = true;
}

async function addFiles(files) {
  const mine = generation;
  pending += files.length;
  for (const file of files) {
    showPending();
    const cv = { id: `CV-${session}-${nextId++}`, name: file.name, text: "" };
    try {
      cv.text = clean(await readCv(file));
      if (cv.text.trim().length < MIN_TEXT) cv.problem = "little or no text, probably a scan. Read this one yourself.";
      else if (cvs.some((c) => c.text === cv.text)) cv.problem = "the same CV is already in the list";
    } catch (e) {
      cv.problem = e.message;
    }
    if (mine !== generation) return; // the list was cleared meanwhile
    pending--;
    cvs.push(cv);
    changed();
  }
  showPending();
}

function showPending() {
  $("reading").textContent = pending ? `Reading files, ${pending} left…` : "";
}

async function copy(text, status, done) {
  try {
    await navigator.clipboard.writeText(text);
    status.textContent = done;
    return true;
  } catch {
    status.textContent = "The browser blocked copying.";
    return false;
  }
}

const WAIT = "Some CVs are still being read. Wait a moment and try again.";
const say = (id, text, bad = true) => { $(id).textContent = text; $(id).className = bad ? "bad-text" : ""; };

function checkItem(c, text) {
  const li = el("li", {}, el("b", {}, c.req));
  if (c.state === "proven") {
    const [a, b] = c.at;
    let from = Math.max(0, a - 60), to = Math.min(text.length, b + 60);
    while (from > 0 && from < a && /\S/.test(text[from - 1])) from++; // do not cut words in half
    while (to < text.length && to > b && /\S/.test(text[to])) to--;
    li.append(el("span", { className: "context" }, (from ? "… " : "") + text.slice(from, a)), el("mark", {}, text.slice(a, b)),
      el("span", { className: "context" }, text.slice(b, to) + (to < text.length ? " …" : "")));
  } else if (c.state === "invented") {
    li.className = "invented";
    li.append(el("q", {}, c.quote), el("div", { className: "bad-text" }, "Not in the CV. This does not count as proof."));
  } else if (c.state === "short") {
    li.append(el("span", {}, `Check by hand: the quote "${c.quote}" is too short to prove anything.`));
  } else {
    li.append(el("span", { className: "context" }, c.note ? `Missing: ${c.note}` : "Missing"));
  }
  return li;
}

function showResults(request, result) {
  const total = request.musts.length;
  const label = { strong: "strong", ok: "ok", weak: "weak", none: "no answer" };
  $("rows").replaceChildren(...result.rows.map((r) => {
    const row = el("article", { className: "row" }, el("h3", {}, r.cv.name,
      el("span", { className: `fit ${r.fit}` }, r.fit === "none" ? label.none : `${label[r.fit]}, ${r.proven} of ${total} proven`)));
    if (r.fit === "none") row.append(el("p", {}, "The AI skipped this CV. Ask it to answer for all CVs, or check this one yourself."));
    for (const f of r.flags) row.append(el("p", { className: "flag" }, f));
    for (const f of r.aiFlags) row.append(el("p", { className: "flag" }, `The AI noted: ${f}`));
    row.append(el("ul", {}, ...r.checks.map((c) => checkItem(c, r.cv.text))));
    if (r.summary) row.append(el("p", { className: "summary" }, `AI's summary, not checked: ${r.summary}`));
    return row;
  }));
  const invented = result.rows.reduce((n, r) => n + r.rejected, 0);
  const proven = result.rows.reduce((n, r) => n + r.proven, 0);
  $("totals").textContent = `${proven} quote(s) found in the CVs, ${invented} not found.`
    + (result.unknown.length ? ` Ignored answers for unknown CVs: ${result.unknown.join(", ")}.` : "");
  $("tsv-status").textContent = "";
  $("results").hidden = false;
  last = { result, musts: request.musts };
}

function check() {
  $("results").hidden = true;
  if (pending) return say("run-status", WAIT);
  if (isRequest($("answer").value)) {
    return say("run-status", "This is the request, not the answer. Paste it into your AI chat first, then paste the chat's reply here.");
  }
  const request = sent ?? makeRequest();
  if (!request) return say("run-status", "First fill in the must-haves and add at least one CV.");
  const answer = parseAnswer($("answer").value);
  if (!answer.length) {
    return say("run-status", $("answer").value.trim()
      ? 'I cannot read this answer. Ask the chat: "Reply again with only the JSON code block", and paste the new answer.'
      : "Paste the chat's answer first.");
  }
  const now = makeRequest();
  const stale = sent && now?.prompt !== sent.prompt;
  say("run-status", stale ? "You changed something after copying. This checks the request you copied." : "", false);
  showResults(request, evaluate(request, answer));
  $("results").scrollIntoView();
  $("results").focus({ preventScroll: true });
}

function clearAll() {
  for (const id of ["title", "musts", "notes", "hide", "answer"]) $(id).value = "";
  cvs = []; generation++; pending = 0; sent = null; last = null;
  $("example-bar").hidden = true;
  say("run-status", "");
  showPending();
  changed();
}

const hasOwnWork = () => $("example-bar").hidden && (cvs.length || pending || $("musts").value.trim() || $("answer").value.trim());

$("example").onclick = async () => {
  if (hasOwnWork() && !confirm("Replace your vacancy and CVs with the example?")) return;
  example ??= await (await fetch("example.json")).json();
  clearAll();
  for (const id of ["title", "musts", "notes", "hide"]) $(id).value = example[id];
  cvs = example.cvs.map((c, i) => ({ id: `CV-${i + 1}`, ...c })); // ids of the recorded answer
  $("example-bar").hidden = false;
  $("tamper").hidden = false;
  changed();
  $("answer").value = example.answer;
  check();
};
$("tamper").onclick = () => {
  $("answer").value = example.falsified;
  check();
  say("run-status", "We falsified the answer for the React developer by hand.", false);
  $("tamper").hidden = true;
};
$("reset").onclick = () => { clearAll(); $("title").focus(); };

$("copy").onclick = async () => {
  if (pending) return say("copy-status", WAIT);
  const request = makeRequest();
  if (!request) return say("copy-status", "First fill in the must-haves and add at least one CV.");
  $("prompt").value = request.prompt;
  sent = request;
  const long = request.prompt.length > 60_000 ? " It is long: if the chat refuses it, use fewer CVs." : "";
  if (await copy(request.prompt, $("copy-status"), `Copied, ${request.cvs.length} CV(s).${long} Keep this page open.`)) {
    $("copy-status").className = "";
  } else {
    $("prompt-box").open = true;
    $("prompt").focus();
    $("prompt").select();
    say("copy-status", "The browser blocked copying. The text is selected below: press Ctrl+C or Cmd+C.");
  }
};
$("prompt").oncopy = () => { if (!pending) sent = makeRequest(); }; // copied by hand
$("run").onclick = check;
$("tsv").onclick = () => last && copy(toTsv(last.result.rows, last.musts), $("tsv-status"), "Copied. Paste it into Excel or Google Sheets.");

for (const id of ["title", "musts", "notes"]) $(id).oninput = () => changed({ list: false });
$("hide").oninput = () => changed();
$("answer").oninput = () => { $("results").hidden = true; };
$("files").onchange = async (e) => { const f = [...e.target.files]; e.target.value = ""; await addFiles(f); };
const drop = $("drop");
drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
drop.ondragleave = () => drop.classList.remove("over");
drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); addFiles([...e.dataTransfer.files]); };
// A file dropped next to the box must not replace the page and wipe the work.
addEventListener("dragover", (e) => e.preventDefault());
addEventListener("drop", (e) => e.preventDefault());
