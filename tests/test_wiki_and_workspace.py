from core.wiki import mark_compiled, pending_raw_files
from core.workspace import workspace_for


def test_pending_and_mark_compiled(tmp_path):
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "a.md").write_text("a", encoding="utf-8")
    (tmp_path / "raw" / ".gitkeep").write_text("", encoding="utf-8")
    (tmp_path / "raw" / "b.md").write_text("b", encoding="utf-8")
    assert pending_raw_files(tmp_path) == ["raw/a.md", "raw/b.md"]
    mark_compiled(tmp_path, ["raw/a.md"], "run-1")
    assert pending_raw_files(tmp_path) == ["raw/b.md"]


def test_workspace_is_sanitized_and_isolated(tmp_path):
    a = workspace_for("coding", "../../etc", root=tmp_path)
    b = workspace_for("coding", "session-2", root=tmp_path)
    assert a != b
    assert tmp_path in a.parents and tmp_path in b.parents
