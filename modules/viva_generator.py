"""
viva_generator.py

Generates the optional Viva Questions section: 20 questions split across
Easy/Medium/Advanced difficulty with model answers, plus a short elevator
pitch and a longer presentation script. Uses the "content" task
(OpenRouter by default) - same writing-quality provider as the paper
itself, since this is still primarily a writing task.

Only generated when the user opts in (PaperConfig.include_viva), since
it roughly doubles generation time for a submission-focused paper.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from modules.code_analyzer import CodeAnalysis, summarize_for_prompt as code_summary
from modules.github_analyzer import RepoMetadata
from modules.readme_analyzer import ReadmeAnalysis, summarize_for_prompt as readme_summary
from modules.repo_summarizer import RepoSummary, summarize_for_prompt as repo_summary_text
from modules.llm_client import get_client

DIFFICULTY_COUNTS = {"Easy": 8, "Medium": 8, "Advanced": 4}


@dataclass
class VivaQuestion:
    difficulty: str
    question: str
    answer: str


@dataclass
class VivaPackage:
    questions: list[VivaQuestion] = field(default_factory=list)
    elevator_pitch: str = ""
    presentation_script: str = ""


def _context_brief(
    metadata: RepoMetadata,
    code_analysis: CodeAnalysis,
    readme_analysis: ReadmeAnalysis,
    repo_summary: RepoSummary | None = None,
) -> str:
    parts = [f"Project: {metadata.full_name}"]
    if repo_summary:
        summary_line = repo_summary_text(repo_summary)
        if summary_line:
            parts.append(summary_line)
    parts += [readme_summary(readme_analysis), code_summary(code_analysis)]
    return "\n".join(parts)


def _generate_questions_for_difficulty(context: str, difficulty: str, count: int) -> list[VivaQuestion]:
    difficulty_guidance = {
        "Easy": "basic conceptual questions about what the project does and the core technologies used",
        "Medium": "questions about design decisions, how specific components work, and why certain "
                  "technologies or approaches were chosen",
        "Advanced": "in-depth questions about architecture trade-offs, scalability, edge cases, "
                    "security considerations, and possible improvements",
    }[difficulty]

    prompt = f"""Project context:
{context}

Generate exactly {count} {difficulty.lower()}-difficulty viva/oral-exam questions about this
project, focused on {difficulty_guidance}. For each question, also provide a concise model answer
(2-4 sentences).

Return the result as a JSON object with this exact shape:
{{"questions": [{{"question": "...", "answer": "..."}}, ...]}}
Return ONLY the JSON object, nothing else."""

    system = "You generate viva/oral examination questions and answers for academic project defences. Always respond with valid JSON only."

    client = get_client("content")
    data = client.generate_json(prompt=prompt, system=system, max_tokens=2500)
    raw_questions = data.get("questions", [])

    return [
        VivaQuestion(difficulty=difficulty, question=q.get("question", "").strip(), answer=q.get("answer", "").strip())
        for q in raw_questions
        if q.get("question")
    ]


def _generate_pitch_and_script(context: str) -> tuple[str, str]:
    prompt = f"""Project context:
{context}

Write two things:
1. A 2-minute elevator pitch for this project (roughly 250-300 words), suitable for quickly
   introducing the project to an examiner or audience.
2. A 5-minute presentation script (roughly 650-750 words) that walks through the problem,
   the approach, the architecture, and the outcome, in a natural spoken tone.

Return the result as a JSON object with this exact shape:
{{"elevator_pitch": "...", "presentation_script": "..."}}
Return ONLY the JSON object, nothing else."""

    system = "You write spoken presentation scripts for academic project demonstrations. Always respond with valid JSON only."

    client = get_client("content")
    data = client.generate_json(prompt=prompt, system=system, max_tokens=3500)
    return data.get("elevator_pitch", "").strip(), data.get("presentation_script", "").strip()


def generate_viva_package(
    metadata: RepoMetadata,
    code_analysis: CodeAnalysis,
    readme_analysis: ReadmeAnalysis,
    repo_summary: RepoSummary | None = None,
) -> VivaPackage:
    """
    Main entry point. Generates questions difficulty-by-difficulty rather
    than all 20 in one call, since smaller, more focused prompts are more
    reliable for structured JSON output.
    """
    context = _context_brief(metadata, code_analysis, readme_analysis, repo_summary)
    package = VivaPackage()

    for difficulty, count in DIFFICULTY_COUNTS.items():
        questions = _generate_questions_for_difficulty(context, difficulty, count)
        package.questions.extend(questions)

    pitch, script = _generate_pitch_and_script(context)
    package.elevator_pitch = pitch
    package.presentation_script = script

    return package
