"""
paper_generator.py

Drives the "content" task (OpenRouter by default, see config.py) through
generating each section of the paper, one at a time. Sections are
generated separately rather than in one giant prompt for three reasons:
  - it keeps each response small enough to be reliable
  - a single weak section can be regenerated later without throwing
    away everything else
  - progress can be shown to the user section-by-section

This module owns its own LLM client - it calls get_client("content")
internally rather than receiving one from the caller. That keeps the
task-to-module mapping in one place (here, and in config.py's routing
table) instead of spread across every call site that happens to invoke
paper generation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from modules.code_analyzer import CodeAnalysis, summarize_for_prompt as code_summary
from modules.readme_analyzer import ReadmeAnalysis, summarize_for_prompt as readme_summary
from modules.repo_summarizer import RepoSummary, summarize_for_prompt as repo_summary_text
from modules.github_analyzer import RepoMetadata
from modules.llm_client import get_client, AllProvidersFailedError


@dataclass
class Author:
    name: str
    department: str = ""
    institution: str = ""
    email: str = ""

    @property
    def affiliation_line(self) -> str:
        parts = [p for p in (self.department, self.institution) if p]
        return ", ".join(parts)


@dataclass
class PaperConfig:
    journal: str = "IEEE"
    page_length: int = 6
    authors: list[Author] = field(default_factory=lambda: [Author(name="Author Name")])
    include_viva: bool = False
    layout: str = "double"  # "single" or "double" column, used by the exporter
    num_figures: int = 2  # 1-4, how many diagrams to generate
    user_provided_results: str = ""  # optional: real output/results the user observed


@dataclass
class PaperDraft:
    title: str
    config: PaperConfig
    sections: dict[str, str] = field(default_factory=dict)
    generation_log: list[str] = field(default_factory=list)


# Roughly how many words each section should get, as a share of the
# total paper. These are weights, not fixed counts.
SECTION_WEIGHTS = {
    "Abstract": 0.5, "Keywords": 0.1, "Introduction": 1.3, "Literature Review": 1.5,
    "Research Gap": 0.7, "Objectives": 0.5, "Proposed Methodology": 1.8,
    "System Architecture": 1.2, "Implementation": 1.5, "Mathematical Model": 1.0,
    "Results and Discussion": 1.6, "Conclusion": 0.6, "Future Scope": 0.5,
    "Acknowledgement": 0.15,
}

WORDS_PER_PAGE = 550

SECTION_SPECIFIC_GUIDANCE = {
    "Abstract": (
        "Write a single dense paragraph (no sub-headings) summarising the problem, "
        "the approach, and the outcome. Do not include citations here."
    ),
    "Keywords": "Return 5 to 8 keywords separated by semicolons, on a single line. No sentences, no numbering.",
    "Literature Review": (
        "Discuss the general landscape of existing approaches in this problem space and how "
        "they relate to this project. Do not fabricate specific citation numbers here - "
        "the References section is generated separately. You may refer to 'prior work' and "
        "'existing systems' in general terms."
    ),
    "System Architecture": (
        "Describe the architecture in prose, referring to the components and data flow. "
        "A diagram is inserted separately by the exporter - do not claim to show a figure inline, "
        "just describe the architecture clearly enough that a diagram would make sense alongside it."
    ),
    "Mathematical Model": (
        "If the project has a clear quantitative or algorithmic basis, formalise it with equations. "
        "If the project genuinely has no mathematical basis (e.g. a simple CRUD app), instead "
        "describe the underlying logical/algorithmic model formally rather than forcing unrelated maths."
    ),
    "Results and Discussion": (
        "Discuss the expected or demonstrated outcomes based on the project's stated purpose and "
        "functionality. Do not invent specific numeric benchmarks, percentages, or dataset sizes "
        "that are not supported by the repository content provided - discuss qualitative outcomes "
        "and functional verification instead, UNLESS the user has supplied real results below, in "
        "which case use those specific real details as the primary basis for this section."
    ),
}

SYSTEM_PROMPT = """You are an academic writing assistant helping a student or researcher draft
a technical research paper based on a real software project. Write in formal academic English,
third person, present or past tense as appropriate for the section. Do not use markdown formatting,
bullet points, or headers inside your answer - write plain prose paragraphs unless the section
specifically calls for a list. Do not repeat the section title in your answer. Do not include
placeholder text like '[insert details here]' - if information is missing, write around it
generally rather than leaving a gap."""


def _token_budget(word_target: int) -> int:
    """
    Translate a target word count into a max_tokens budget. The floor
    matters more than it looks: reasoning-capable models (e.g. Groq's
    gpt-oss, also reachable via OpenRouter) spend part of the budget
    "thinking" before writing visible output, so a tight budget sized
    only for a short section can let the model exhaust the whole budget
    on reasoning and return nothing at all. 1500 is enough headroom for
    reasoning plus a short section; longer sections scale up from there.
    """
    return max(1500, min(6000, word_target * 4))


def _compute_word_targets(sections: list[str], page_length: int) -> dict[str, int]:
    total_words = page_length * WORDS_PER_PAGE
    total_weight = sum(SECTION_WEIGHTS.get(s, 0.5) for s in sections)
    targets = {}
    for section in sections:
        weight = SECTION_WEIGHTS.get(section, 0.5)
        targets[section] = max(40, round(total_words * weight / total_weight))
    return targets


def _sections_for_page_length(page_length: int) -> list[str]:
    core = [
        "Abstract", "Keywords", "Introduction", "Proposed Methodology",
        "System Architecture", "Implementation", "Results and Discussion", "Conclusion",
    ]
    if page_length <= 4:
        return core

    extended = core[:3] + ["Literature Review", "Research Gap", "Objectives"] + core[3:]
    if page_length <= 8:
        return extended + ["Future Scope"]

    return extended + ["Mathematical Model", "Future Scope", "Acknowledgement"]


def _build_context_brief(
    metadata: RepoMetadata,
    code_analysis: CodeAnalysis,
    readme_analysis: ReadmeAnalysis,
    repo_summary: RepoSummary | None = None,
) -> str:
    """
    A single condensed block describing the project, reused as context
    in every section prompt. The LLM-generated repo_summary (if
    available) goes first since it's the most readable, synthesised
    view - the heuristic details underneath back it up with specifics.
    """
    parts = [f"Repository: {metadata.full_name}", f"GitHub description: {metadata.description or 'not provided'}"]

    if repo_summary:
        summary_line = repo_summary_text(repo_summary)
        if summary_line:
            parts.append(summary_line)

    parts += [
        f"Primary language: {metadata.primary_language or 'unknown'}",
        "",
        readme_summary(readme_analysis),
        "",
        code_summary(code_analysis),
    ]
    return "\n".join(parts)


def _derive_title(metadata: RepoMetadata, readme_analysis: ReadmeAnalysis) -> str:
    """Prefer the README's own title; fall back to a cleaned-up repo name.
    Strips any stray HTML tags defensively - readme_analyzer already does
    this, but the title ends up printed verbatim on the paper, so it is
    worth a second guard here rather than trusting a single layer."""
    if readme_analysis.has_readme and readme_analysis.title:
        title = readme_analysis.title
    else:
        title = metadata.repo.replace("-", " ").replace("_", " ").title()
    return re.sub(r"<[^>]+>", "", title).strip()


def generate_section(section_name: str, context_brief: str, journal: str, word_target: int, extra_context: str = "") -> str:
    """Generate a single section's text via the content task. Raises
    AllProvidersFailedError if every provider for this task fails."""
    guidance = SECTION_SPECIFIC_GUIDANCE.get(section_name, "")
    extra_block = f"\n\n{extra_context}" if extra_context else ""

    prompt = f"""Project context:
{context_brief}

Task: Write the "{section_name}" section of an academic research paper about the project
described above, formatted for {journal} submission style.

Target length: approximately {word_target} words. {guidance}{extra_block}

Write only the section content itself, nothing else - no title, no "Here is the section" preamble."""

    client = get_client("content")
    response = client.generate(prompt=prompt, system=SYSTEM_PROMPT, max_tokens=_token_budget(word_target))
    return response.text


def generate_paper(
    metadata: RepoMetadata,
    code_analysis: CodeAnalysis,
    readme_analysis: ReadmeAnalysis,
    paper_config: PaperConfig,
    repo_summary: RepoSummary | None = None,
    progress_callback=None,
) -> PaperDraft:
    """
    Generate every section of the paper in sequence. If a section fails
    after all providers/retries are exhausted, its text is replaced with
    a clear placeholder rather than crashing the whole run - the review
    engine or the user can regenerate it afterward.
    """
    title = _derive_title(metadata, readme_analysis)
    context_brief = _build_context_brief(metadata, code_analysis, readme_analysis, repo_summary)
    section_list = _sections_for_page_length(paper_config.page_length)
    word_targets = _compute_word_targets(section_list, paper_config.page_length)

    draft = PaperDraft(title=title, config=paper_config)

    for i, section_name in enumerate(section_list):
        if progress_callback:
            progress_callback(section_name, i + 1, len(section_list))

        try:
            extra_context = ""
            if section_name == "Results and Discussion" and paper_config.user_provided_results.strip():
                extra_context = (
                    "The user has provided the following real output/results they observed while "
                    "running this project themselves. Use these actual details as the primary basis "
                    "for this section rather than generic or hypothetical language - refer to them "
                    "specifically and concretely:\n"
                    f'"""\n{paper_config.user_provided_results.strip()}\n"""'
                )

            text = generate_section(section_name, context_brief, paper_config.journal, word_targets[section_name], extra_context=extra_context)
            draft.sections[section_name] = text
            draft.generation_log.append(f"OK: {section_name} ({len(text.split())} words)")

        except AllProvidersFailedError as e:
            placeholder = (
                f"[This section could not be generated automatically. "
                f"All configured LLM providers failed: {e}. "
                f"Please regenerate this section or write it manually.]"
            )
            draft.sections[section_name] = placeholder
            draft.generation_log.append(f"FAILED: {section_name} - {e}")

    return draft


def regenerate_section(
    draft: PaperDraft,
    section_name: str,
    metadata: RepoMetadata,
    code_analysis: CodeAnalysis,
    readme_analysis: ReadmeAnalysis,
    repo_summary: RepoSummary | None = None,
    extra_instruction: str = "",
) -> str:
    """Regenerate a single section in place, optionally with an extra
    instruction. Returns the new text; the caller decides whether to
    overwrite draft.sections[section_name]."""
    context_brief = _build_context_brief(metadata, code_analysis, readme_analysis, repo_summary)
    section_list = _sections_for_page_length(draft.config.page_length)
    word_targets = _compute_word_targets(section_list, draft.config.page_length)
    word_target = word_targets.get(section_name, 250)

    guidance = SECTION_SPECIFIC_GUIDANCE.get(section_name, "")
    extra = f"\n\nAdditional instruction: {extra_instruction}" if extra_instruction else ""

    prompt = f"""Project context:
{context_brief}

Task: Rewrite the "{section_name}" section of an academic research paper about the project
described above, formatted for {draft.config.journal} submission style.

Target length: approximately {word_target} words. {guidance}{extra}

Write only the section content itself, nothing else."""

    client = get_client("content")
    response = client.generate(prompt=prompt, system=SYSTEM_PROMPT, max_tokens=_token_budget(word_target))
    return response.text
