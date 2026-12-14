"""Documents attached to a prompt become text (reusing the knowledge converters' file formats)."""
from pathlib import Path

DOC = {".txt", ".md", ".markdown", ".docx", ".pdf", ".pptx"}
MAX_DOC_CHARS = 80_000


def document_text(path, extract):
    """extract: the Markdown converter (knowledge.extract), injected to keep modules independent."""
    body = extract(Path(path))
    note = " [truncated]" if len(body) > MAX_DOC_CHARS else ""
    return f"File {Path(path).name}{note}:\n{body[:MAX_DOC_CHARS]}"
