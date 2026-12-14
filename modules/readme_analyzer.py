"""
readme_analyzer.py

Finds and parses the repository's README into structured sections. The
README is often the richest source of "what does this project actually
do and why", so it feeds directly into the paper's Abstract,
Introduction, and Objectives.

Two things worth calling out, both learned from a real prior bug:
  - the title usually comes from the PREAMBLE (before the first markdown
    header), not the first header itself - some READMEs write their
    title as raw HTML ("<h1>Project</h1>") rather than markdown "#",
    which would otherwise be missed entirely and the next real header
    picked up as the title by mistake.
  - HTML tags need stripping from every extracted field, or they show up
    as literal visible text ("<h1>...</h1>") in the generated paper.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

README_FILENAMES = ["README.md", "readme.md", "Readme.md", "README.rst", "README.txt", "README"]

FEATURE_HEADER_HINTS = ("feature", "highlight", "what it does", "capabilities")
INSTALL_HEADER_HINTS = ("install", "setup", "getting started", "quick start")
USAGE_HEADER_HINTS = ("usage", "how to use", "running", "example")


@dataclass
class ReadmeAnalysis:
    has_readme: bool
    title: str
    description: str
    features: list[str] = field(default_factory=list)
    installation_text: str = ""
    usage_text: str = ""
    raw_sections: dict[str, str] = field(default_factory=dict)
    word_count: int = 0


def find_readme_path(root_path: Path) -> Path | None:
    root_path = Path(root_path)
    for filename in README_FILENAMES:
        candidate = root_path / filename
        if candidate.is_file():
            return candidate
    return None


def _strip_html_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text).strip()


def _split_into_sections(markdown_text: str) -> tuple[str, dict[str, str]]:
    header_pattern = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)
    matches = list(header_pattern.finditer(markdown_text))

    if not matches:
        return markdown_text.strip(), {}

    preamble = markdown_text[: matches[0].start()].strip()
    sections: dict[str, str] = {}

    for i, match in enumerate(matches):
        header_text = match.group(2).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(markdown_text)
        body = markdown_text[start:end].strip()
        if header_text in sections and len(sections[header_text]) >= len(body):
            continue
        sections[header_text] = body

    return preamble, sections


def _strip_markdown_noise(text: str) -> str:
    """Remove badges, HTML comments, HTML tags, and markdown reference-style
    link definitions ("[name]: https://...") so prompts (and the title,
    used verbatim in the final paper) aren't polluted with markup."""
    text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = _strip_html_tags(text)
    text = re.sub(r"^\s*\[[^\]]+\]:\s*\S+\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_title(preamble: str, first_header: str | None, fallback: str) -> str:
    """
    Preamble is checked FIRST, not the first markdown header. Some
    READMEs write their title as raw HTML ("<h1>Project</h1>") sitting
    in the preamble before any markdown header exists - if we checked
    first_header first, we'd miss that entirely and pick up the next
    real section header (e.g. "## Features") as the title by mistake.
    """
    lines = [line.strip() for line in preamble.splitlines() if line.strip()]
    if lines:
        first_line = _strip_html_tags(lines[0].lstrip("#").strip())
        if first_line and len(first_line) < 100:
            return first_line

    if first_header:
        cleaned = _strip_html_tags(first_header)
        if cleaned and len(cleaned) < 100:
            return cleaned

    return fallback


def _extract_bullet_list(text: str) -> list[str]:
    bullets = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(("-", "*", "+")) or re.match(r"^\d+\.", line):
            cleaned = re.sub(r"^[-*+]\s*|\d+\.\s*", "", line).strip()
            cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned)
            if cleaned:
                bullets.append(cleaned)
    return bullets


def _find_section_by_hints(sections: dict[str, str], hints: tuple[str, ...]) -> str:
    for header, body in sections.items():
        if any(hint in header.lower() for hint in hints):
            return body
    return ""


def analyze_readme(root_path: Path) -> ReadmeAnalysis:
    readme_path = find_readme_path(Path(root_path))
    if readme_path is None:
        return ReadmeAnalysis(has_readme=False, title="", description="")

    raw_text = readme_path.read_text(errors="ignore")
    preamble, sections = _split_into_sections(raw_text)

    first_header = next(iter(sections), None)
    fallback_title = Path(root_path).name
    title = _extract_title(preamble, first_header, fallback_title)

    description_lines = [
        line for line in preamble.splitlines()
        if line.strip()
        and not line.strip().startswith("#")
        and not line.strip().startswith("![")
        and _strip_html_tags(line).strip() != title
    ]
    description = _strip_markdown_noise(" ".join(description_lines))[:600]

    if not description and first_header:
        description = _strip_markdown_noise(sections[first_header])[:600]

    features_text = _find_section_by_hints(sections, FEATURE_HEADER_HINTS)
    features = _extract_bullet_list(features_text) if features_text else []

    installation_text = _strip_markdown_noise(_find_section_by_hints(sections, INSTALL_HEADER_HINTS))[:1500]
    usage_text = _strip_markdown_noise(_find_section_by_hints(sections, USAGE_HEADER_HINTS))[:1500]

    cleaned_sections = {h: _strip_markdown_noise(b) for h, b in sections.items()}

    return ReadmeAnalysis(
        has_readme=True,
        title=title,
        description=description,
        features=features,
        installation_text=installation_text,
        usage_text=usage_text,
        raw_sections=cleaned_sections,
        word_count=len(raw_text.split()),
    )


def summarize_for_prompt(analysis: ReadmeAnalysis) -> str:
    if not analysis.has_readme:
        return "No README file was found in this repository."

    lines = [f"Project title (from README): {analysis.title}"]
    if analysis.description:
        lines.append(f"Description: {analysis.description}")
    if analysis.features:
        lines.append("Stated features:\n" + "\n".join(f"  - {f}" for f in analysis.features[:15]))
    if analysis.usage_text:
        lines.append(f"Usage notes (excerpt): {analysis.usage_text[:400]}")
    return "\n".join(lines)
