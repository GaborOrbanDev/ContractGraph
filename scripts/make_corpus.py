"""
Render the test corpus to PDF and check it against the ground truth.

    uv run python scripts/make_corpus.py

The prose in corpus_documents.py and the ground truth in data/corpus/*.gt.yaml are
two hand-written artefacts. The prose cannot be generated from the ground truth —
being natural rather than schema-shaped is the whole point of it — so the two can
drift apart silently. The check at the end of this script is what stops that: every
literal value the ground truth claims must appear verbatim in the rendered text, or
the build fails.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml
from pypdf import PdfReader
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "corpus"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus_documents import DOCUMENTS  # noqa: E402

BASE = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=BASE["Normal"], fontName="Times-Roman",
                      fontSize=10.5, leading=15, alignment=TA_JUSTIFY,
                      spaceAfter=7)
CLAUSE = ParagraphStyle("clause", parent=BODY, leftIndent=14 * mm,
                        firstLineIndent=-14 * mm)
HEAD = ParagraphStyle("head", parent=BASE["Normal"], fontName="Times-Bold",
                      fontSize=10.5, leading=14, spaceBefore=11, spaceAfter=5)
TITLE = ParagraphStyle("title", parent=BASE["Normal"], fontName="Times-Bold",
                       fontSize=15, leading=19, alignment=1, spaceAfter=3)
REFERENCE = ParagraphStyle("ref", parent=BASE["Normal"], fontName="Times-Roman",
                           fontSize=9, leading=12, alignment=1, spaceAfter=16)
SIGCELL = ParagraphStyle("sig", parent=BASE["Normal"], fontName="Times-Roman",
                         fontSize=9.5, leading=14)


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Times-Roman", 8)
    canvas.drawCentredString(A4[0] / 2, 14 * mm, f"Page {doc.page}")
    canvas.drawRightString(A4[0] - 20 * mm, 14 * mm, doc.reference)
    canvas.restoreState()


def _signature_block(signatures: list[dict]) -> Table:
    """A signature panel: who signed, in what capacity, where and when. No
    handwriting graphic — the extraction agent reads text, and the date and place
    are what cg:Signature is after."""
    cells = [Paragraph(
        f"{s['party']}<br/><br/><br/>"
        f"____________________________<br/>"
        f"<b>{s['name']}</b><br/>{s['capacity']}<br/><br/>"
        f"Signed at {s['place']} on {s['date']}.", SIGCELL) for s in signatures]
    # Two to a row; a tri-partite agreement leaves the third cell blank.
    rows = [cells[i:i + 2] for i in range(0, len(cells), 2)]
    rows[-1] += [""] * (2 - len(rows[-1]))
    table = Table(rows, colWidths=[82 * mm, 82 * mm])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (0, 0), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
    ]))
    return table


def render(document: dict) -> Path:
    path = OUT / document["filename"]
    doc = BaseDocTemplate(str(path), pagesize=A4,
                          leftMargin=25 * mm, rightMargin=25 * mm,
                          topMargin=22 * mm, bottomMargin=22 * mm,
                          title=document["title"], author="ContractGraph test corpus")
    doc.reference = document["reference"]
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=_footer)])

    story = [Paragraph(document["title"], TITLE),
             Paragraph(document["reference"], REFERENCE)]
    for block in document["blocks"]:
        kind = block[0]
        if kind == "h":
            story.append(Paragraph(block[1], HEAD))
        elif kind == "p":
            story.append(Paragraph(block[1], BODY))
        elif kind == "c":
            story.append(Paragraph(f"{block[1]}   {block[2]}", CLAUSE))
        elif kind == "sig":
            story.append(KeepTogether([Spacer(1, 8), _signature_block(block[1])]))
        elif kind == "pb":
            story.append(PageBreak())
    doc.build(story)
    return path


# --------------------------------------------------------------------------- #
#  Ground truth cross-check
# --------------------------------------------------------------------------- #

# Keys whose values are references or modelling choices rather than words on the
# page: a slug pointing at another entry, an ontology class, a SKOS concept, or a
# paraphrase. Requiring 'Payment' or 'katrin_vogel' to appear verbatim would push
# the prose back towards being the form this corpus exists to avoid.
SKIP_KEYS = {"type", "kind", "obligor", "obligee", "agent", "anchor", "unit",
             "vat", "document", "on_behalf_of", "by", "expected_identity",
             "note", "id", "currency", "summary", "trigger", "person", "role",
             "people_are_not_linked"}


def literals(node, key=None):
    """Every value the ground truth asserts that ought to be readable in the PDF.

    Structural values are skipped: an ontology class or a SKOS concept is a
    modelling decision, not a phrase in the document, and requiring 'Payment' to
    appear verbatim would push the prose back towards being a form.
    """
    if isinstance(node, dict):
        for k, v in node.items():
            if k not in SKIP_KEYS:
                yield from literals(v, k)
    elif isinstance(node, list):
        for item in node:
            yield from literals(item, key)
    elif isinstance(node, (str, int, float)) and not isinstance(node, bool):
        yield key, str(node)


def normalise(text: str) -> str:
    """PDF extraction inserts and drops whitespace, and reportlab renders quotes
    and dashes as typographic forms. Compare on a form that ignores both."""
    text = (text.replace("’", "'").replace("‘", "'")
                .replace("“", '"').replace("”", '"')
                .replace("–", "-").replace("—", "-")
                .replace(" ", " "))
    return re.sub(r"\s+", " ", text).strip().lower()


def as_written(key: str, value: str) -> list[str]:
    """The forms a value may legitimately take in the prose."""
    if key in ("effective_date", "term_end", "date", "signed_on", "delivered_on"):
        year, month, day = value.split("-")
        months = ["January", "February", "March", "April", "May", "June", "July",
                  "August", "September", "October", "November", "December"]
        return [f"{int(day)} {months[int(month) - 1]} {year}"]
    if key in ("amount", "amount_value"):
        return [f"{int(value):,}", str(value)]
    return [value]


def check(document: dict, pdf: Path) -> list[str]:
    gt_path = OUT / (pdf.stem + ".gt.yaml")
    if not gt_path.exists():
        return [f"no ground truth at {gt_path.name}"]
    text = normalise("\n".join(page.extract_text() or "" for page in PdfReader(pdf).pages))
    problems = []
    for key, value in literals(yaml.safe_load(gt_path.read_text())):
        if not any(normalise(form) in text for form in as_written(key, value)):
            problems.append(f"{key} = {value!r} is claimed by the ground truth "
                            f"but does not appear in the document")
    return problems


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    failures = 0
    for document in DOCUMENTS:
        pdf = render(document)
        pages = len(PdfReader(pdf).pages)
        problems = check(document, pdf)
        status = "ok" if not problems else f"{len(problems)} PROBLEM(S)"
        print(f"{pdf.name:42s} {pages:2d} pages  {status}")
        for problem in problems:
            print(f"    - {problem}")
        failures += len(problems)
    print()
    print("ground truth and prose agree" if not failures
          else f"{failures} mismatch(es) between ground truth and prose")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
