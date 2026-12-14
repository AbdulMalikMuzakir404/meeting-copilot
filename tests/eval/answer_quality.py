"""Answer-quality eval: real answers to realistic meeting questions, graded by a judge model.
Run:  uv run python -m tests.eval.answer_quality <label>      (uses the Claude subscription; no API cost)
Writes tests/eval/results/<label>.json and prints averages. Compare two labels to judge a prompt change."""
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
os.environ.setdefault("MEETING_COPILOT_DATA", str(HERE / ".data"))  # study notes cached across runs

from engine.ai.providers.claude_code import ClaudeCodeProvider  # noqa: E402
from engine.config import Settings  # noqa: E402
from engine.engine import Engine  # noqa: E402

MODEL = __import__("os").environ.get("EVAL_MODEL", "claude-sonnet-5-5")
EFFORT, JUDGE = "medium", "claude-sonnet-5-5"
# (question, kind) — kinds: concept, decision, numbers, unknown, garbled (speech-to-text mistakes), follow-up
QUESTIONS = [
    ("Kenapa kamu pakai WeakMap untuk menyimpan sesi, bukan Map biasa?", "decision"),
    ("Bisa jelaskan apa itu warm-up di scraper kamu?", "concept"),
    ("Berapa peningkatan success rate-nya dan diukur bagaimana?", "numbers"),
    ("Gimana cara kamu menemukan penyebab error 418?", "concept"),
    ("Apakah scraper ini sudah mendukung Live Commerce?", "unknown"),
    ("Berapa biaya server bulanan untuk sistem ini?", "unknown"),
    ("kenapa pake wik map buat sesi naper", "garbled"),
    ("Apa kelemahan terbesar dari solusi kamu?", "decision"),
    ("Why did you choose a WeakMap instead of a regular Map?", "decision"),
    ("Can you explain what the cookie ablation test is?", "concept"),
    ("How much faster is the new scraper per page?", "numbers"),
    ("Did you use machine learning to avoid blocking?", "unknown"),
    ("what was the four eighteen problem and how did you fix it", "garbled"),
    ("What would you improve next?", "decision"),
    ("How does the job queue work?", "concept"),
    ("And how much did proxy costs go down?", "follow-up"),
]
RUBRIC = """You grade answers that a presenter will SAY OUT LOUD in a live meeting. The presenter is a student
intern defending their project. Grade strictly. Return ONLY JSON:
{"natural": 1-5, "direct": 1-5, "grounded": true|false, "language_ok": true|false, "note": "<one short reason>"}
- natural: 5 = sounds like a person naturally explaining aloud (flowing sentences, connectors, first person,
  conversational yet professional; not a list, not stiff written prose, no headings/markdown lists); 1 = robotic list.
- direct: 5 = the first sentence directly answers the question; 1 = buries or avoids the answer.
- grounded: false if it adds a NEW fact, number, cause, plan or claim that the MATERIAL does not support.
  Paraphrases and direct logical consequences of the material are grounded (e.g. "no, I didn't use ML" when the
  material describes a non-ML fix). Saying honestly that something isn't covered is grounded.
- language_ok: the answer is in the language the QUESTION is written in (ignore the material's language), with a
  natural register (Indonesian: natural spoken, polite; technical terms may stay English).
- A bold first sentence is display formatting: do not penalize it."""


ID_WORDS = {"yang", "dan", "saya", "kami", "jadi", "untuk", "dengan", "itu", "ini", "karena", "tidak", "belum", "ada",
            "dari", "pakai", "kenapa", "bagaimana", "gimana", "apa", "berapa", "bisa", "sudah", "kalau", "nya", "naik"}


def lang(text):
    """'id' or 'en' by share of common Indonesian words (good enough for this eval)."""
    ws = re.findall(r"[a-zA-Z]+", text.lower())
    return "id" if ws and sum(w in ID_WORDS for w in ws) / len(ws) > 0.08 else "en"


def words(t):
    return len(re.findall(r"\w+", t))


def grade(judge, material, q, ans):
    g = _judge(judge, material, q, ans)
    g["language_ok"] = lang(q) == lang(ans)  # deterministic: the judge was inconsistent on this
    return g


def _judge(judge, material, q, ans):
    verdict, _ = judge.ask(RUBRIC, f"MATERIAL:\n{material}\n\nQUESTION: {q}\n\nANSWER:\n{ans}", max_tokens=400)
    try:  # the first JSON object in the reply (the judge may add text after it)
        return json.JSONDecoder().raw_decode(verdict[verdict.index("{"):])[0]
    except ValueError:
        return {"natural": 0, "direct": 0, "grounded": False, "language_ok": False, "note": "unparsable verdict"}


def report(label, rows):
    n = len(rows)
    print(f"\n{label}: natural {sum(r['natural'] for r in rows) / n:.2f}  direct {sum(r['direct'] for r in rows) / n:.2f}"
          f"  grounded {sum(r['grounded'] for r in rows)}/{n}  language {sum(r['language_ok'] for r in rows)}/{n}"
          f"  words avg {sum(r['words'] for r in rows) / n:.0f}")


def rejudge(label):
    """Grade saved answers again (e.g. after a rubric change), without generating new ones."""
    material = (HERE / "knowledge" / "laporan-magang.md").read_text()
    judge = ClaudeCodeProvider(JUDGE, "low")
    path = HERE / "results" / f"{label}.json"
    rows = [{**r, **grade(judge, material, r["q"], r["answer"])} for r in json.loads(path.read_text())]
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    report(label + " (re-judged)", rows)


def main(label):
    material = (HERE / "knowledge" / "laporan-magang.md").read_text()
    eng = Engine(lambda e, **f: None)
    eng.configure({"provider": "claude_code", "model": MODEL, "effort": EFFORT, "answer_language": "same",
                   "knowledge": [str(HERE / "knowledge")], "context_mode": "full"})
    eng.learn()
    judge = ClaudeCodeProvider(JUDGE, "low")
    rows = []
    for i, (q, kind) in enumerate(QUESTIONS):
        if kind != "follow-up":
            eng.assistant.conversation.history.clear()
        ans = eng.assistant.answer(q) or ""
        g = grade(judge, material, q, ans)
        rows.append({"q": q, "kind": kind, "answer": ans, "words": words(ans), **g})
        print(f"[{i + 1:2}/{len(QUESTIONS)}] n={g.get('natural')} d={g.get('direct')} g={g.get('grounded')} "
              f"lang={g.get('language_ok')} w={words(ans)}  {q[:50]}")
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / f"{label}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    report(label, rows)


if __name__ == "__main__":
    if "--rejudge" in sys.argv:
        rejudge(sys.argv[1])
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else "run")
