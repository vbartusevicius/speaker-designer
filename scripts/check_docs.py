"""Prove what a script can prove about the docs: links, anchors and images work; settings and API routes are documented."""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE_BLOCK = re.compile(r"^( *)```.*?^\1```", re.M | re.S)
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)|(?:href|src|srcset)=\"([^\"]+)\"")
HEADING = re.compile(r"^#{1,6} +(.+?) *#*$", re.M)
SETTING = re.compile(r"environ(?:\.get\(|\[)\s*\"([A-Z_]+)\"")
ROUTE = re.compile(r"@app\.(get|post|delete)\(\"(/api/[^\"]+)\"")


def doc_files(root: Path) -> list[Path]:
    return sorted([*root.glob("*.md"), *(root / "docs").rglob("*.md")])


def anchors(markdown: str) -> set[str]:
    """Heading anchors the way GitHub builds them, plus explicit id/name attributes."""
    found: set[str] = set()
    text = CODE_BLOCK.sub("", markdown)
    for heading in HEADING.findall(text):
        plain = re.sub(r"<[^>]+>|\[([^\]]*)\]\([^)]*\)", r"\1", heading).replace("`", "").replace("*", "").lower()
        slug = "".join(c for c in plain if c in " -_" or unicodedata.category(c)[0] in "LN").replace(" ", "-")
        copies = sum(1 for a in found if re.fullmatch(re.escape(slug) + r"(-\d+)?", a))
        found.add(f"{slug}-{copies}" if copies else slug)
    return found | set(re.findall(r"(?:id|name)=\"([^\"]+)\"", text))


def link_problems(root: Path) -> list[str]:
    out = []
    for page in doc_files(root):
        text = page.read_text()
        for match in LINK.finditer(CODE_BLOCK.sub(lambda m: "\n" * m.group().count("\n"), text)):
            target = match.group(1) or match.group(2)
            if re.match(r"[a-z]+:", target):
                continue
            path, _, anchor = target.partition("#")
            goal = (page.parent / path).resolve() if path else page
            if not goal.exists():
                out.append(f"{page.relative_to(root)}: missing file {target}")
            elif anchor and goal.suffix == ".md" and anchor not in anchors(goal.read_text()):
                out.append(f"{page.relative_to(root)}: missing heading {target}")
    return out


def undocumented(root: Path) -> list[str]:
    docs = "\n".join(p.read_text() for p in doc_files(root) if p.name != "AGENTS.md")
    code = "\n".join(p.read_text() for p in (root / "app").rglob("*.py"))
    settings = [f"setting {name} is not documented" for name in sorted(set(SETTING.findall(code))) if f"`{name}`" not in docs]
    routes = [f"route {verb.upper()} {path} is not documented" for verb, path in ROUTE.findall(code)
              if f"`{verb.upper()} {path}`" not in docs]
    return settings + routes


def main() -> int:
    problems = link_problems(ROOT) + undocumented(ROOT)
    print("\n".join(problems) or f"{len(doc_files(ROOT))} pages: links, images, settings and routes are fine")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
