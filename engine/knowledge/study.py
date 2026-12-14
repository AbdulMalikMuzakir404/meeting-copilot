"""Learn once, keep forever: the AI's study notes of the knowledge, cached on disk by content hash.
The same files never get studied twice; changed files get a new cache entry."""
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from .extract import estimate_tokens, extract

LEARN_VERSION = "1"  # bump when extraction or the learn prompt changes, so caches are rebuilt


def cache_key(files):
    h = hashlib.sha256(LEARN_VERSION.encode())
    for f in files:
        h.update(Path(f).name.encode())
        try:
            h.update(Path(f).read_bytes())
        except OSError:  # locked / no access: studied without it (load_or_learn reports it)
            h.update(b"<unreadable>")
    return h.hexdigest()[:16]


def glossary_from_notes(notes):
    lines = [l for l in notes.splitlines() if l.strip().upper().startswith("GLOSSARY")]
    return lines[-1].split(":", 1)[-1].strip()[:400] if lines else ""


@dataclass
class Study:
    notes: str
    material: str
    files: list = field(default_factory=list)
    learned_now: bool = False

    @property
    def glossary(self):
        return glossary_from_notes(self.notes)


class StudyCache:
    def __init__(self, root):
        self.root = Path(root)

    def load_or_learn(self, files, learn, on_learning=None, relearn=False, on_skip=None):
        """learn(material) -> notes text (the AI call). on_learning(n_files, tokens) is told before studying.
        A file that cannot be read (corrupt, encrypted, locked) is skipped and reported via on_skip(path, error)."""
        d = self.root / cache_key(files)
        notes_file, material_file = d / "notes.md", d / "knowledge.md"
        learned_now = False
        if relearn or not (notes_file.exists() and material_file.exists()):
            d.mkdir(parents=True, exist_ok=True)
            parts = []
            for f in files:
                try:
                    parts.append(f"# {f.name}\n{extract(f).strip()}")
                except Exception as e:  # one bad file must not block studying the others
                    on_skip and on_skip(f, e)
            if not parts:
                raise RuntimeError("None of the knowledge files could be read.")
            material = "\n\n".join(parts)
            material_file.write_text(material, encoding="utf-8")
            on_learning and on_learning(len(files), estimate_tokens(material))
            t = time.time()
            notes_file.write_text(learn(material), encoding="utf-8")
            (d / "sources.json").write_text(json.dumps([str(f) for f in files], indent=1), encoding="utf-8")
            (d / "learned.json").write_text(json.dumps({"seconds": round(time.time() - t)}), encoding="utf-8")
            learned_now = True
        return Study(notes_file.read_text(encoding="utf-8"), material_file.read_text(encoding="utf-8"),
                     list(files), learned_now)
