"""Check a report for leftover editorial placeholders and draft notes before submitting it.

    python3 -m src.evaluation.check_report path/to/report.docx [more files ...]

Works on .md, .txt, .tex, .html and .docx (no extra packages needed). Prints every suspicious line
with its location and exits with status 1 if anything is found, so it can be used before each submission.
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

PATTERNS = [
    ("bracketed placeholder", re.compile(
        r"\[[^\]\n]{0,80}\b(model name|version|confirm|todo|tbd|tbc|insert|add|fill|placeholder|citation needed|"
        r"name|number|date|x{2,}|n=\?|\?{1,})\b[^\]\n]{0,80}\]", re.I)),
    # A bare number in brackets next to a percent sign, e.g. "approximately [85]%" or "[90%]": a draft estimate
    # that was never finalised. Plain citation markers such as "[3]" are not flagged.
    ("bracketed number/estimate", re.compile(r"\[\s*[~≈<>]?\s*\d+(?:\.\d+)?\s*(?:-\s*\d+(?:\.\d+)?\s*)?%\s*\]|"
                                             r"\[\s*[~≈<>]?\s*\d+(?:\.\d+)?(?:\s*-\s*\d+(?:\.\d+)?)?\s*\]\s*%")),
    ("curly/angle placeholder", re.compile(r"(\{\{[^}]*\}\}|<<[^>]*>>|<(insert|add|name|todo)[^>]*>)", re.I)),
    ("draft marker", re.compile(r"\b(TODO|TBD|TBC|FIXME|XXX)\b")),
    ("editor instruction", re.compile(
        r"\b(add|insert|fill in|update|confirm|check|verify)\b[^.\n]{0,40}\b(reviewer|rater|annotator)s?\b"
        r"[^.\n]{0,20}\b(count|counts|number|names?)\b", re.I)),
    ("draft attribution note", re.compile(
        r"(contributions?\b[^.\n]{0,60}\b(to be|not yet|pending|confirm|verify|tbd|draft)|"
        r"\b(to be|not yet|pending)\b[^.\n]{0,30}\b(confirmed|verified)\b[^.\n]{0,40}\bcontribut)", re.I)),
    ("unresolved question marks", re.compile(r"\?\?+")),
]


def _docx_paragraphs(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8", "replace")
    paragraphs = []
    for para in re.findall(r"<w:p[ >].*?</w:p>", xml, flags=re.S):
        text = "".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", para, flags=re.S))
        paragraphs.append(re.sub(r"&lt;", "<", re.sub(r"&gt;", ">", re.sub(r"&amp;", "&", text))))
    return paragraphs


def read_lines(path: Path) -> list[str]:
    if path.suffix.casefold() == ".docx":
        return _docx_paragraphs(path)
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def check(path: Path) -> list[tuple[int, str, str]]:
    hits = []
    for number, line in enumerate(read_lines(path), start=1):
        for label, pattern in PATTERNS:
            if pattern.search(line):
                hits.append((number, label, line.strip()))
                break
    return hits


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    total = 0
    for path in args.files:
        hits = check(path)
        total += len(hits)
        unit = "paragraph" if path.suffix.casefold() == ".docx" else "line"
        for number, label, text in hits:
            print(f"{path}:{unit} {number}: {label}: {text[:160]}")
    print(f"\n{total} item(s) to resolve." if total else "No placeholders or draft notes found.")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
