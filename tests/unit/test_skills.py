from engine.ai import prompts
from engine.skills import load_skills, match_skills
from engine.skills.loader import parse


def test_builtin_skills_load_with_their_roles():
    by_name = {s.name: s for s in load_skills()}
    assert {"spoken-answer", "explain-concept", "defend-decision", "tricky-or-unknown", "numbers-and-results"} <= {
        n for n, s in by_name.items() if s.use == "answer"}
    assert by_name["meeting-summary"].use == "meeting" and "internal-comms" in by_name["follow-up"].body


def test_user_skills_load_match_and_broken_ones_are_reported(tmp_path):
    (tmp_path / "pitch").mkdir()
    (tmp_path / "pitch" / "SKILL.md").write_text(
        "---\nname: investor-pitch\ndescription: >\n  Answering investor questions about revenue, market size\n"
        "  and growth.\n---\nLead with the metric.\n")
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "SKILL.md").write_text("no frontmatter here")
    errors = []
    skills = load_skills(tmp_path, on_error=lambda p, e: errors.append(p))
    user = [s for s in skills if s.use == "user"]
    assert [s.name for s in user] == ["investor-pitch"] and len(errors) == 1
    assert match_skills("What is your revenue growth this year?", user)[0].name == "investor-pitch"
    assert match_skills("Kenapa pakai WeakMap?", user) == []


def test_disabled_skills_are_left_out():
    assert "explain-concept" not in [s.name for s in load_skills(disabled=["explain-concept"])]


def test_frontmatter_parser_handles_folded_descriptions():
    meta, body = parse("---\nname: x\ndescription: >\n  line one\n  line two\n---\nBody")
    assert meta == {"name": "x", "description": "line one line two"} and body == "Body"


def test_system_prompt_is_stable_and_user_skills_go_in_the_question():
    answer = [s for s in load_skills() if s.use == "answer"]
    a = prompts.system_prompt("notes", "material", "same", "full", "medium", answer)
    assert a == prompts.system_prompt("notes", "material", "same", "full", "medium", answer)  # cache prefix
    assert "## spoken-answer" in a and "About 60-90 words" in a and "language the QUESTION" in a
    user = load_skills()[0]
    msg = prompts.user_message("q", [], False, skills=[user])
    assert f"## {user.name}" in msg and f"## {user.name}" not in prompts.user_message("q", [], False)
