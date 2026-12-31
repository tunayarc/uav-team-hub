"""Every link in our Markdown files leads to a file, and to a heading, that exists."""

import re
from pathlib import Path
from urllib.parse import unquote

import pytest
from django.conf import settings

ROOT = Path(settings.BASE_DIR)
# Not ours (copied skills), not in git, or not written by hand.
SKIPPED = {".claude", ".agents", ".git", ".venv", "var", "node_modules"}

FENCE = re.compile(r"^( *)(`{3,}|~{3,}).*?^ *\2 *$", re.M | re.S)
LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
WEB = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


def markdown_files() -> list[Path]:
    found = []
    for folder, folders, names in ROOT.walk():
        folders[:] = [name for name in folders if name not in SKIPPED]
        found += [folder / name for name in names if name.endswith(".md")]
    return sorted(found)


def without_code(text: str) -> str:
    text = FENCE.sub("", text)
    return re.sub(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)", lambda code: "`" * len(code[0]), text)


def anchors(text: str) -> set[str]:
    """The names GitHub gives to the headings: lower case, no punctuation, dashes for spaces."""
    found: dict[str, int] = {}
    names = set(re.findall(r"<a (?:id|name)=\"([^\"]+)\"", text))
    for heading in re.findall(r"^#{1,6} +(.+?) *#*$", FENCE.sub("", text), re.M):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        count = found.get(slug, 0)
        found[slug] = count + 1
        names.add(f"{slug}-{count}" if count else slug)
    return names


def broken_links(file: Path) -> list[str]:
    broken = []
    for link in LINK.findall(without_code(file.read_text("utf-8"))):
        if WEB.match(link):
            continue  # a web address: the tests do not use the network
        name, _, anchor = unquote(link).partition("#")
        target = file.parent / name if name else file
        if not target.exists():
            broken.append(f"{link}: no such file")
        elif anchor and target.suffix == ".md" and anchor not in anchors(target.read_text("utf-8")):
            broken.append(f"{link}: no such heading")
    return broken


@pytest.mark.parametrize("file", markdown_files(), ids=lambda f: f.relative_to(ROOT).as_posix())
def test_no_link_is_broken(file):
    assert broken_links(file) == []


def test_every_guide_is_in_the_index():
    folder = ROOT / "docs/guides"
    index = (folder / "README.md").read_text("utf-8")
    guides = {file.name for file in folder.glob("*.md")} - {"README.md"}
    assert guides == set(re.findall(r"\]\(([a-z-]+\.md)\)", index))


def test_what_counts_as_broken(tmp_path):
    (tmp_path / "other.md").write_text(
        "# Öne thing: `a` & b\n\n## Twice\n\n## Twice\n\n```sh\n# no heading\n```\n", "utf-8"
    )
    page = tmp_path / "page.md"
    page.write_text(
        "[ok](other.md) [ok](other.md#öne-thing-a--b) [ok](other.md#twice-1) [ok](https://a.b)\n"
        "[`code`](gone.md) ![](gone.png) [x](other.md#no-heading) [x](#here) `[no](link.md)`\n\n"
        "1. a list\n\n   ```sh\n   [no](link.md)\n   ```\n\n[after](late.md)\n",
        "utf-8",
    )
    assert broken_links(page) == [
        "gone.md: no such file",
        "gone.png: no such file",
        "other.md#no-heading: no such heading",
        "#here: no such heading",
        "late.md: no such file",
    ]
