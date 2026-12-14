"""Read SKILL.md files and pick the ones that fit a question."""
import re
from dataclasses import dataclass
from pathlib import Path

BUILTIN_DIR = Path(__file__).parent / "builtin"
MAX_BODY_CHARS = 12_000  # a user skill longer than this is cut (keeps requests sane)


@dataclass
class Skill:
    name: str
    description: str
    body: str
    builtin: bool
    path: str
    # "answer": part of every answer prompt; "meeting": used for summaries/follow-ups; "user": matched per question
    use: str = "user"


def parse(text):
    """-> (frontmatter dict, body). Minimal YAML: `key: value` and folded `key: >` / `key: |` blocks."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        raise ValueError("SKILL.md must start with a --- frontmatter block")
    meta, key = {}, None
    for line in m.group(1).splitlines():
        kv = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if kv and not line.startswith(" "):
            key, value = kv.group(1), kv.group(2).strip()
            meta[key] = "" if value in (">", "|", ">-", "|-") else value.strip("\"'")
        elif key and line.strip():
            meta[key] = (meta[key] + " " + line.strip()).strip()
    if not meta.get("name") or not meta.get("description"):
        raise ValueError("SKILL.md needs a name and a description")
    return meta, m.group(2).strip()


def load_skills(user_dir=None, disabled=(), on_error=None):
    """Built-in skills, then the user's. A broken user skill is reported via on_error(path, error) and skipped."""
    skills = []
    sources = [(BUILTIN_DIR, True)] + ([(Path(user_dir).expanduser(), False)] if user_dir else [])
    for root, builtin in sources:
        if not root.is_dir():
            continue
        for f in sorted(root.glob("*/SKILL.md")):
            try:
                meta, body = parse(f.read_text(encoding="utf-8", errors="replace"))
            except (OSError, ValueError) as e:
                on_error and on_error(str(f), e)
                continue
            if meta["name"] in disabled:
                continue
            skills.append(Skill(meta["name"], meta["description"], body[:MAX_BODY_CHARS], builtin, str(f),
                                meta.get("use", "user") if builtin else "user"))
    return skills


_WORD = re.compile(r"[a-zA-ZÀ-ɏ]{4,}")
_STOP = {"this", "that", "with", "when", "what", "from", "your", "their", "they", "have", "will", "should", "about",
         "use", "user", "skill", "yang", "untuk", "dengan", "dari", "atau", "akan", "pada", "ketika", "apakah"}


def match_skills(question, skills, limit=2, min_overlap=2):
    """User skills whose description shares enough words with the question (cheap, no model call)."""
    q = {w.lower() for w in _WORD.findall(question)} - _STOP
    scored = []
    for s in skills:
        if s.use != "user":
            continue
        overlap = len(q & ({w.lower() for w in _WORD.findall(s.description + " " + s.name)} - _STOP))
        if overlap >= min_overlap:
            scored.append((overlap, s.name, s))
    return [s for _, _, s in sorted(scored, key=lambda t: (-t[0], t[1]))[:limit]]
