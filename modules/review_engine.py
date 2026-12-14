"""
review_engine.py

After paper_generator.py produces a first draft, this module asks the
LLM to critique each section (clarity, relevance, depth, academic tone)
and gives it a score out of 10. Sections scoring below the threshold get
regenerated once with the critique fed back in as an instruction, which
tends to fix the specific problem instead of just re-rolling blindly.

Uses the "content" task (OpenRouter by default) for both the scoring
calls and the regeneration (via paper_generator.regenerate_section,
which owns its own content-task client).

This is a genuine second LLM pass over the whole paper, so it roughly
doubles total generation time - meant to run after the initial draft
completes, not interleaved with it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from modules.code_analyzer import CodeAnalysis
from modules.github_analyzer import RepoMetadata
from modules.paper_generator import PaperDraft, regenerate_section
from modules.readme_analyzer import ReadmeAnalysis
from modules.repo_summarizer import RepoSummary
from modules.llm_client import get_client, AllProvidersFailedError

DEFAULT_SCORE_THRESHOLD = 6

REVIEW_SYSTEM_PROMPT = """You are a strict academic peer reviewer. You evaluate a single section of a
research paper for clarity, academic tone, relevance to the stated project, and internal consistency.
You are not evaluating factual correctness of external claims - focus on writing quality and fit for
an academic paper. Always respond with valid JSON only."""


@dataclass
class SectionReview:
    section_name: str
    score: int
    feedback: str
    was_regenerated: bool = False


@dataclass
class ReviewReport:
    reviews: list[SectionReview] = field(default_factory=list)

    @property
    def average_score(self) -> float:
        if not self.reviews:
            return 0.0
        return sum(r.score for r in self.reviews) / len(self.reviews)

    @property
    def weak_sections(self) -> list[str]:
        return [r.section_name for r in self.reviews if r.score < DEFAULT_SCORE_THRESHOLD]


def _review_section(section_name: str, section_text: str) -> tuple[int, str]:
    prompt = f"""Section name: {section_name}
Section text:
\"\"\"
{section_text}
\"\"\"

Evaluate this section on a scale of 1 to 10, where 10 is excellent academic writing that clearly
fits an IEEE/Springer/Elsevier/ACM style research paper, and 1 is unusable. Consider: clarity,
academic tone, appropriate length and depth for this section type, and whether it reads like a
genuine paper section rather than a generic essay.

Return a JSON object with this exact shape:
{{"score": <integer 1-10>, "feedback": "<one or two sentences on what, if anything, should improve>"}}
Return ONLY the JSON object."""

    client = get_client("content")
    data = client.generate_json(prompt=prompt, system=REVIEW_SYSTEM_PROMPT, max_tokens=1200)
    score = max(1, min(10, int(data.get("score", 5))))
    feedback = str(data.get("feedback", "")).strip()
    return score, feedback


def review_and_improve(
    draft: PaperDraft,
    metadata: RepoMetadata,
    code_analysis: CodeAnalysis,
    readme_analysis: ReadmeAnalysis,
    repo_summary: RepoSummary | None = None,
    score_threshold: int = DEFAULT_SCORE_THRESHOLD,
    progress_callback=None,
) -> ReviewReport:
    """
    Reviews every section in the draft. Any section scoring below
    score_threshold gets regenerated once with the reviewer's feedback
    folded in as an instruction, then re-scored so the report reflects
    the final state of the paper, not the pre-fix state.

    Mutates draft.sections in place for any section that gets improved.
    Returns a ReviewReport describing what happened.
    """
    report = ReviewReport()
    section_names = list(draft.sections.keys())

    for i, section_name in enumerate(section_names):
        if progress_callback:
            progress_callback(section_name, i + 1, len(section_names))

        section_text = draft.sections[section_name]

        # Don't bother reviewing a section that already failed generation -
        # there's nothing meaningful to critique.
        if section_text.startswith("[This section could not be generated"):
            report.reviews.append(SectionReview(section_name, score=0, feedback="Generation failed; not reviewed."))
            continue

        try:
            score, feedback = _review_section(section_name, section_text)
        except AllProvidersFailedError:
            report.reviews.append(SectionReview(section_name, score=5, feedback="Review call failed; kept as-is."))
            continue

        was_regenerated = False

        if score < score_threshold:
            try:
                improved_text = regenerate_section(
                    draft, section_name, metadata, code_analysis, readme_analysis, repo_summary=repo_summary,
                    extra_instruction=f"A reviewer gave this section a low score with the feedback: "
                                       f"\"{feedback}\" Address this feedback directly in the rewrite.",
                )
                draft.sections[section_name] = improved_text
                was_regenerated = True
                try:
                    score, feedback = _review_section(section_name, improved_text)
                except AllProvidersFailedError:
                    pass  # keep the original score/feedback if re-review fails
            except AllProvidersFailedError:
                pass  # keep the original (weak) section rather than losing it entirely

        report.reviews.append(SectionReview(section_name, score, feedback, was_regenerated))

    return report
