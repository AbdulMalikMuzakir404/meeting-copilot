"""Any supported file -> compact Markdown: headings, bullets and tables kept; repeated footers, page numbers
and Obsidian markup dropped, so the AI reads less and understands more."""
import re
from pathlib import Path


def clean(text):
    return [re.sub(r"[ \t ]+", " ", l).strip() for l in text.splitlines()]


def drop_repeats(pages):
    """Remove lines repeated on most pages/slides (footers, headers) and bare page numbers: they only cost tokens."""
    sets = [set(l for l in pg if l) for pg in pages]
    common = {l for l in set().union(*sets) if len(pages) > 2 and sum(l in s for s in sets) > len(pages) / 2}
    return [[l for l in pg if l and l not in common and not re.fullmatch(r"\d{1,3}", l)] for pg in pages]


def md_table(rows):
    if not rows:
        return []
    out = [f"| {' | '.join(rows[0])} |", "|" + " --- |" * len(rows[0])]
    return out + [f"| {' | '.join(r)} |" for r in rows[1:]]


def docx_to_md(p):
    from docx import Document
    from docx.table import Table
    out = []
    for block in Document(p).iter_inner_content():
        if isinstance(block, Table):
            out += md_table([[" ".join(clean(c.text)) for c in r.cells] for r in block.rows])
            continue
        text = " ".join(clean(block.text))
        if not text:
            continue
        m = re.match(r"Heading (\d)", block.style.name if block.style is not None else "")
        out.append(("#" * int(m.group(1)) + " " + text) if m else text)
    return "\n".join(out)


def pptx_to_md(p):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    def shape_lines(sh):
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            return [l for s in sh.shapes for l in shape_lines(s)]
        if sh.has_table:
            return md_table([[" ".join(clean(c.text)) for c in r.cells] for r in sh.table.rows])
        return clean(sh.text_frame.text) if sh.has_text_frame else []

    slides, notes = [], []
    for slide in Presentation(p).slides:
        slides.append([l for sh in slide.shapes for l in shape_lines(sh)])
        nf = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
        notes.append(" ".join(clean(nf.text)) if nf else "")
    out = []
    for i, (lines, note) in enumerate(zip(drop_repeats(slides), notes), 1):
        if lines or note:
            out.append(f"## Slide {i}: {lines[0] if lines else ''}".rstrip(": "))
            out += [l if l.startswith("|") else f"- {l}" for l in lines[1:]]
            out += [f"> Speaker notes: {note}"] * bool(note)
    return "\n".join(out)


def pdf_to_md(p):
    from pypdf import PdfReader
    pages = drop_repeats([clean(pg.extract_text() or "") for pg in PdfReader(p).pages])
    return "\n".join(f"## Page {i}\n" + "\n".join(pg) for i, pg in enumerate(pages, 1) if pg)


def obsidian_clean(text):
    """Markdown/Obsidian notes: drop YAML frontmatter and embeds, turn [[link|alias]] into plain text."""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    text = re.sub(r"!\[\[[^\]]*\]\]", "", text)
    return re.sub(r"\[\[([^\]|]*)\|?([^\]]*)\]\]", lambda m: m.group(2) or m.group(1), text)


def extract(p):
    """Any supported file -> compact Markdown (what the AI studies and answers from)."""
    p = Path(p)
    s = p.suffix.lower()
    if s == ".docx":
        return docx_to_md(p)
    if s == ".pptx":
        return pptx_to_md(p)
    if s == ".pdf":
        return pdf_to_md(p)
    text = obsidian_clean(p.read_text(encoding="utf-8", errors="replace"))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(clean(text)))


def estimate_tokens(text):
    return len(text) // 4  # rough; good enough for a UI hint
