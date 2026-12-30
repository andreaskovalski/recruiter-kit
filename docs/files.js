// Reads PDF and DOCX inside the browser. Nothing is uploaded.
const MAX_MB = 20;
let pdfjs;

async function pdfText(buffer) {
  if (!pdfjs) {
    pdfjs = await import("./vendor/pdfjs/pdf.min.mjs");
    pdfjs.GlobalWorkerOptions.workerSrc = new URL("./vendor/pdfjs/pdf.worker.min.mjs", import.meta.url).href;
  }
  const task = pdfjs.getDocument({ data: new Uint8Array(buffer), isEvalSupported: false, disableFontFace: true });
  try {
    const pdf = await task.promise;
    const pages = [];
    for (let n = 1; n <= Math.min(pdf.numPages, 10); n++) {
      const { items } = await (await pdf.getPage(n)).getTextContent();
      pages.push(items.map((i) => (i.str ?? "") + (i.hasEOL ? "\n" : "")).join(""));
    }
    return pages.join("\n");
  } catch (e) {
    throw new Error(e?.name === "PasswordException" ? "the PDF is password-protected" : "the PDF cannot be read");
  } finally {
    await task.destroy();
  }
}

/** Minimal ZIP reader: returns the text of the entries whose names match. */
async function unzip(buffer, wanted) {
  const v = new DataView(buffer), out = new Map();
  let end = buffer.byteLength - 22;
  while (end >= 0 && v.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0) throw new Error("this is not a valid DOCX file");
  let p = v.getUint32(end + 16, true);
  for (let n = v.getUint16(end + 10, true); n > 0; n--) {
    const method = v.getUint16(p + 10, true), size = v.getUint32(p + 20, true), full = v.getUint32(p + 24, true);
    const nameLen = v.getUint16(p + 28, true), start = v.getUint32(p + 42, true);
    const name = new TextDecoder().decode(new Uint8Array(buffer, p + 46, nameLen));
    if (wanted.test(name)) {
      if (full > MAX_MB * 4e6) throw new Error("the document is too large");
      const from = start + 30 + v.getUint16(start + 26, true) + v.getUint16(start + 28, true);
      let stream = new Blob([new Uint8Array(buffer, from, size)]).stream();
      if (method === 8) stream = stream.pipeThrough(new DecompressionStream("deflate-raw"));
      out.set(name, await new Response(stream).text());
    }
    p += 46 + nameLen + v.getUint16(p + 30, true) + v.getUint16(p + 32, true);
  }
  return out;
}

function wordXmlText(xml) {
  const doc = new DOMParser().parseFromString(xml, "application/xml");
  let out = "";
  (function walk(node) {
    for (const c of node.children) {
      const tag = c.localName;
      if (tag === "Fallback" || tag === "del" || tag === "instrText") continue; // duplicates and deleted text
      if (tag === "t") out += c.textContent;
      else if (tag === "tab") out += c.parentNode.localName === "tabs" ? "" : " ";
      else if (tag === "br" || tag === "cr") out += "\n";
      else if (tag === "noBreakHyphen") out += "-";
      else {
        walk(c);
        if (tag === "p" || tag === "tr") out += "\n";
      }
    }
  })(doc.documentElement);
  return out.replace(/\n{3,}/g, "\n\n");
}

async function docxText(buffer) {
  const parts = await unzip(buffer, /^word\/(?:document|header\d*|footer\d*)\.xml$/);
  if (!parts.has("word/document.xml")) throw new Error("this is not a valid DOCX file");
  const rank = (n) => (n.includes("header") ? 0 : n.includes("document") ? 1 : 2);
  return [...parts].sort(([a], [b]) => rank(a) - rank(b)).map(([, xml]) => wordXmlText(xml)).join("\n");
}

export async function readCv(file) {
  const ext = file.name.toLowerCase().split(".").pop();
  if (file.size > MAX_MB * 1e6) throw new Error(`larger than ${MAX_MB} MB`);
  if (ext === "pdf") return pdfText(await file.arrayBuffer());
  if (ext === "docx") return docxText(await file.arrayBuffer());
  if (ext === "txt") return file.text();
  throw new Error("only PDF, DOCX and TXT work here; open it in Word and save as DOCX or PDF");
}
