"""
repo_summarizer.py

New in this rebuild: an LLM-generated qualitative summary of the
repository, layered on top of the heuristic code_analyzer.py /
readme_analyzer.py output rather than replacing it. The heuristics stay
because they are fast, free, and reliable for concrete facts (which
frameworks, which API routes); this module adds the thing heuristics
are bad at - a plain-English read on what the project is actually FOR
and how its pieces fit together, which later feeds into the paper's
Introduction and Objectives sections.

Uses the "repo_analysis" task (Groq by default, see config.py) since
this is a fast, low-stakes summarisation task, not the main writing
work - no need for a slower, more expensive model here.
"""

from __future__ import annotations

from dataclasses import dataclass

from modules.code_analyzer import CodeAnalysis, summarize_for_prompt as code_summary
from modules.readme_analyzer import ReadmeAnalysis, summarize_for_prompt as readme_summary
from modules.github_analyzer import RepoMetadata
from modules.llm_client import get_client, AllProvidersFailedError

SYSTEM_PROMPT = (
    "You are a senior software engineer quickly reading an unfamiliar codebase to brief a "
    "colleague. Be concrete and specific to what was actually detected - do not invent features, "
    "libraries, or functionality that weren't mentioned in the provided context. If the context is "
    "sparse, keep your summary correspondingly brief and general rather than filling gaps with guesses."
)


@dataclass
class RepoSummary:
    summary_text: str
    provider_used: str
    generation_failed: bool = False
    failure_reason: str = ""


def _build_context(metadata: RepoMetadata, code_analysis: CodeAnalysis, readme_analysis: ReadmeAnalysis) -> str:
    return "\n\n".join([
        f"Repository: {metadata.full_name}",
        f"GitHub description: {metadata.description or 'not provided'}",
        f"Primary language: {metadata.primary_language or 'unknown'}",
        readme_summary(readme_analysis),
        code_summary(code_analysis),
    ])


def summarize_repository(metadata: RepoMetadata, code_analysis: CodeAnalysis, readme_analysis: ReadmeAnalysis) -> RepoSummary:
    """
    Main entry point. Never raises - if the LLM call fails, returns a
    RepoSummary with generation_failed=True and an empty summary_text,
    so callers can fall back to the heuristic-only context brief instead
    of losing the whole pipeline over what's essentially a nice-to-have
    enrichment step.
    """
    context = _build_context(metadata, code_analysis, readme_analysis)

    prompt = f"""Here is what was automatically detected about a GitHub repository:

{context}

Write a concise 3-4 sentence summary explaining what this project actually does, who it's likely
for, and how its main pieces (frontend/backend/ML/data, whichever apply) fit together. Write in
plain prose, no headers or bullet points. Base this only on the information given above."""

    try:
        client = get_client("repo_analysis")
        response = client.generate(prompt=prompt, system=SYSTEM_PROMPT, max_tokens=1500)
        return RepoSummary(summary_text=response.text, provider_used=response.provider)

    except (AllProvidersFailedError, RuntimeError) as e:
        return RepoSummary(summary_text="", provider_used="", generation_failed=True, failure_reason=str(e))


def summarize_for_prompt(summary: RepoSummary) -> str:
    """Render for inclusion in later prompts (e.g. paper_generator's context brief).
    Returns an empty string on failure so callers can simply skip it, rather
    than needing to special-case a failure message leaking into the paper."""
    if summary.generation_failed or not summary.summary_text:
        return ""
    return f"LLM-generated project summary: {summary.summary_text}"
