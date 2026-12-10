"""One-off build script: data/domains/css/syllabus.json from the official FPSC syllabus PDF text.

Run manually, once (not part of CI, not part of the running app):
    .venv\\Scripts\\python -m scripts.build_syllabus

Inputs are research artifacts that are NOT committed to git (research/colab/output/ is gitignored) -- this
script only runs where that research output already exists locally. Its *output*,
data/domains/css/syllabus.json, is the only thing committed and the only thing any other code depends on.

Sourcing discipline (see specs/dataset.md and the Phase 2 plan): the syllabus PDF is one of several documents
chunked into research/colab/output/.../07_Processed_Chunks/pdf_chunks.jsonl. That file's `subject` field was
assigned by a generic per-page heading scan across ALL source documents and is NOT reliable for picking out
the syllabus PDF's own pages -- a chunk tagged `subject: "Current Affairs"` can come from an unrelated economic
survey. So this script identifies syllabus pages by **document identity** (`source_url` matching the exact
Wayback Machine URL recorded in research/colab/sources.json), never by the `subject` tag, and then does its
own "PAPER: <NAME> (<N> MARKS)" heading detection on that filtered, page-ordered text.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES_JSON = ROOT / "research" / "colab" / "sources.json"
CHUNKS_JSONL = (
    ROOT
    / "research"
    / "colab"
    / "output"
    / "InterviewIQ_Dataset"
    / "07_Processed_Chunks"
    / "pdf_chunks.jsonl"
)
OUT_PATH = ROOT / "data" / "domains" / "css" / "syllabus.json"

RUNNING_HEADER_RE = re.compile(r"\d+\s+Revised Scheme and Syllabus for CSS Competitive Examination", re.I)
PAPER_HEADER_RE = re.compile(r"PAPER:\s*([A-Z0-9&,./()\s\-]+?)\s*\(\s*(\d+)\s*MARKS\s*\)")
# Roman numerals I..XXX as literal alternatives, longest first so e.g. "XV" isn't cut at "X".
_ROMANS = []
_VALS = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
         (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def _to_roman(n: int) -> str:
    out = []
    for val, sym in _VALS:
        while n >= val:
            out.append(sym)
            n -= val
    return "".join(out)


for _n in range(1, 31):
    _ROMANS.append(_to_roman(_n))
_ROMANS.sort(key=len, reverse=True)
ROMAN_SPLIT_RE = re.compile(r"(?<![A-Za-z])(" + "|".join(_ROMANS) + r")\.\s+")


def load_canonical_names() -> dict[str, str]:
    data = json.loads(SOURCES_JSON.read_text(encoding="utf-8"))
    names = data["pdf_sources"][0]["verified"]["subjects_detected_by_heading_scan"]
    return {n.upper(): n for n in names}


def load_syllabus_source_meta() -> dict:
    data = json.loads(SOURCES_JSON.read_text(encoding="utf-8"))
    src = data["pdf_sources"][0]
    return {
        "title": src["source_title"],
        "url": src["url"],
        "note": (
            "Official FPSC content via Wayback Machine snapshot (captured 2024-11-04); currency for "
            "CE-2027 specifically has not been independently re-confirmed against a live fpsc.gov.pk "
            "source -- re-check fpsc.gov.pk by hand each exam cycle."
        ),
        "checked_on": "2026-12-10",
    }


def load_syllabus_pages(source_url: str) -> list[dict]:
    pages = []
    with CHUNKS_JSONL.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("source_url") == source_url:
                pages.append(rec)
    pages.sort(key=lambda r: r["page_number"])
    if not pages:
        raise SystemExit(f"No chunks found for source_url={source_url!r} in {CHUNKS_JSONL}")
    return pages


def clean(text: str) -> str:
    return RUNNING_HEADER_RE.sub(" ", text)


NO_TEXT_EXTRACTED_PLACEHOLDER = (
    "No topic breakdown could be extracted from the source page(s) for this paper -- re-check the "
    "official syllabus PDF by hand for this subject."
)


def split_topics(text: str, page: int) -> list[dict]:
    text = text.strip()
    matches = list(ROMAN_SPLIT_RE.finditer(text))
    if not matches:
        snippet = text[:400].strip()
        return [{"text": snippet if snippet else NO_TEXT_EXTRACTED_PLACEHOLDER, "page": page}]
    topics = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        topic_text = text[start:end].strip()
        if topic_text:
            topics.append({"text": topic_text, "page": page})
    return topics


def _normalise_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "", s.upper())


def build_sections(pages: list[dict]) -> list[dict]:
    canonical = load_canonical_names()
    sections: list[dict] = []
    current = None  # {"name", "marks", "header", "page", "text": [...]}

    for rec in pages:
        page_no = rec["page_number"]
        cleaned = clean(rec["content"])
        m = PAPER_HEADER_RE.search(cleaned)
        if m:
            raw_name = m.group(1).strip()
            marks = int(m.group(2))
            header = m.group(0).strip()  # the literal matched substring -- never reconstructed
            name = canonical.get(raw_name.upper(), raw_name.title())
            # Build-time hard check: the header actually matched on this page must really name this
            # subject (allowing only "&"/punctuation normalisation), and must contain "PAPER:". A failure
            # here means the regex matched something that isn't a real paper heading -- abort rather than
            # emit a mislabelled entry (this is exactly the class of bug that produced the Current Affairs
            # / economic-survey mix-up found during planning).
            if "PAPER:" not in header.upper():
                raise SystemExit(f"Refusing match without a 'PAPER:' heading on page {page_no}: {header!r}")
            if _normalise_name(name) not in _normalise_name(header):
                raise SystemExit(f"Refusing heading on page {page_no}: {name!r} not found in {header!r}")
            current = {
                "name": name,
                "marks": marks,
                "header": header,
                "page": page_no,
                "text": [cleaned[m.end():]],
            }
            sections.append(current)
        elif current is not None:
            current["text"].append(cleaned)
    return sections


def to_syllabus_json(sections: list[dict]) -> dict:
    seen_names: dict[str, int] = {}
    subjects = []
    for sec in sections:
        name = sec["name"]
        if name in seen_names:
            # A paper split across a page gap with no header repeat (shouldn't happen given our walk,
            # but guard anyway): merge into the first occurrence instead of creating a duplicate.
            idx = seen_names[name]
            subjects[idx]["topics"].extend(split_topics(" ".join(sec["text"]), sec["page"]))
            continue
        full_text = " ".join(sec["text"])
        subjects.append(
            {
                "name": name,
                "marks": sec["marks"],
                "header": sec["header"],
                "page": sec["page"],
                "topics": split_topics(full_text, sec["page"]),
            }
        )
        seen_names[name] = len(subjects) - 1
    return {"subjects": subjects, "source": load_syllabus_source_meta()}


def main() -> None:
    meta = load_syllabus_source_meta()
    pages = load_syllabus_pages(meta["url"])
    sections = build_sections(pages)
    result = to_syllabus_json(sections)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(result['subjects'])} subjects to {OUT_PATH}")


if __name__ == "__main__":
    main()
