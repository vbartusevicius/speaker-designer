"""The docs checker must notice each kind of problem it promises to find."""
from __future__ import annotations

from pathlib import Path

from scripts.check_docs import anchors, link_problems, undocumented


def test_anchors_follow_github():
    page = "# My `API` & rules\n## Same\n## Same\n```\n# not a heading\n```\n<a id=\"own\"></a>\n"
    assert anchors(page) == {"my-api--rules", "same", "same-1", "own"}


def test_broken_links_images_and_undocumented_names_are_found(tmp_path: Path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "app").mkdir()
    (tmp_path / "docs" / "a.md").write_text("# Start here\n")
    (tmp_path / "README.md").write_text(
        "[ok](docs/a.md#start-here) [web](https://example.com) [gone](docs/b.md)\n[bad](docs/a.md#nope)\n<img src=\"x.png\">\n`KNOWN` `GET /api/known`\n")
    (tmp_path / "app" / "m.py").write_text(
        'os.environ.get("KNOWN")\nos.environ["SECRET_ONE"]\n@app.get("/api/known")\n@app.post("/api/hidden")\n')
    assert link_problems(tmp_path) == [
        "README.md: missing file docs/b.md", "README.md: missing heading docs/a.md#nope", "README.md: missing file x.png"]
    assert undocumented(tmp_path) == ["setting SECRET_ONE is not documented", "route POST /api/hidden is not documented"]
