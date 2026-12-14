from engine import knowledge as kn


def test_drop_repeats_removes_footers_and_page_numbers():
    pages = [["Title A", "body a", "Footer", "1"], ["Title B", "body b", "Footer", "2"], ["Title C", "Footer", "3"]]
    assert kn.drop_repeats(pages) == [["Title A", "body a"], ["Title B", "body b"], ["Title C"]]


def test_obsidian_markdown_is_cleaned():
    md = "---\ntags: [x]\n---\nSee [[Note A|alias]] and [[Note B]] ![[img.png]] done"
    assert kn.obsidian_clean(md) == "See alias and Note B  done"


def test_extract_docx_pptx_and_folder_skips(tmp_path):
    from docx import Document
    from pptx import Presentation
    from pptx.util import Inches
    d = Document()
    d.add_heading("Bab 1", level=1)
    d.add_paragraph("Isi bab.")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text, t.cell(1, 0).text, t.cell(1, 1).text = "A", "B", "1", "2"
    d.save(tmp_path / "r.docx")
    md = kn.extract(tmp_path / "r.docx")
    assert "# Bab 1" in md and "Isi bab." in md and "| A | B |" in md

    prs = Presentation()
    for title in ("Satu", "Dua", "Tiga"):
        s = prs.slides.add_slide(prs.slide_layouts[5])
        s.shapes.title.text = title
        s.shapes.add_textbox(Inches(1), Inches(5), Inches(4), Inches(1)).text_frame.text = "Footer sama"
    prs.save(tmp_path / "s.pptx")
    md = kn.extract(tmp_path / "s.pptx")
    assert "## Slide 2: Dua" in md and "Footer sama" not in md

    (tmp_path / ".obsidian").mkdir()
    (tmp_path / ".obsidian" / "x.md").write_text("config")
    (tmp_path / "note.md").write_text("hello")
    files, missing = kn.knowledge_files([tmp_path, tmp_path / "nope.pdf"])
    assert {f.name for f in files} == {"r.docx", "s.pptx", "note.md"} and missing == [str(tmp_path / "nope.pdf")]


def test_cache_key_changes_with_content(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("one")
    k = kn.cache_key([f])
    f.write_text("two")
    assert kn.cache_key([f]) != k


def test_study_cache_learns_once(tmp_path):
    (tmp_path / "k.md").write_text("WeakMap dipakai.")
    calls = []
    cache = kn.StudyCache(tmp_path / "cache")
    first = cache.load_or_learn([tmp_path / "k.md"], lambda m: calls.append(m) or "notes\nGLOSSARY: WeakMap")
    second = cache.load_or_learn([tmp_path / "k.md"], lambda m: calls.append(m) or "never")
    assert first.learned_now and not second.learned_now and len(calls) == 1
    assert second.glossary == "WeakMap" and "WeakMap dipakai." in second.material


def test_one_unreadable_file_does_not_block_the_others(tmp_path):
    from engine.knowledge.study import StudyCache
    good, bad = tmp_path / "good.md", tmp_path / "broken.docx"
    good.write_text("WeakMap is used for sessions.")
    bad.write_bytes(b"this is not a zip/docx")
    skipped = []
    study = StudyCache(tmp_path / "cache").load_or_learn([bad, good], lambda m: "notes", on_skip=lambda f, e: skipped.append(f.name))
    assert skipped == ["broken.docx"] and "WeakMap" in study.material



def test_folder_and_a_file_inside_it_are_studied_once(tmp_path):
    from engine.knowledge.files import knowledge_files
    (tmp_path / "vault").mkdir()
    (tmp_path / "vault" / "a.md").write_text("a")
    files, missing = knowledge_files([str(tmp_path / "vault"), str(tmp_path / "vault" / "a.md")])
    assert len(files) == 1 and missing == []


def test_empty_and_non_utf8_text_files_do_not_crash(tmp_path):
    from engine.knowledge.extract import extract
    (tmp_path / "empty.md").write_text("")
    (tmp_path / "latin1.txt").write_bytes("café résumé".encode("latin-1"))
    assert extract(tmp_path / "empty.md") == ""
    assert "caf" in extract(tmp_path / "latin1.txt")
