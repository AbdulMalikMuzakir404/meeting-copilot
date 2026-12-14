"""Which files the user gave as knowledge (files and folders, Obsidian-aware)."""
from pathlib import Path

TEXT = {".txt", ".md", ".markdown"}
SUPPORTED = TEXT | {".docx", ".pdf", ".pptx"}
SKIP_DIRS = {".obsidian", ".trash", ".git", "node_modules", "__pycache__"}


def knowledge_files(entries):
    """Expand files and folders (recursively) into a sorted list of supported files."""
    files, missing = set(), []
    for e in entries:
        p = Path(e).expanduser().resolve()
        if p.is_dir():
            files |= {f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in SUPPORTED
                      and not f.name.startswith((".", "~$"))
                      and not SKIP_DIRS & set(f.relative_to(p).parts)}
        elif p.is_file() and p.suffix.lower() in SUPPORTED:
            files.add(p)
        else:
            missing.append(str(e))
    return sorted(files), missing
