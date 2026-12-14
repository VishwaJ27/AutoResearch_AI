"""
main.py

Command-line entry point for AutoResearch AI.

Walks the user through:
  1. GitHub repo URL input
  2. Paper configuration (journal, page length, authors, options)
  3. Cloning + analysis (heuristic + LLM summary)
  4. Diagram generation
  5. Section-by-section paper generation
  6. Optional review & improvement pass
  7. Reference generation
  8. Optional viva package generation
  9. PDF + LaTeX export

Usage:
    python main.py
    python main.py --url https://github.com/owner/repo
    python main.py --url https://github.com/owner/repo --journal IEEE --pages 8 --no-review
"""

from __future__ import annotations

import argparse
import sys
import textwrap
import time
from pathlib import Path

# ── bootstrap check ──────────────────────────────────────────────────────────
try:
    import config
except ImportError as e:
    print(f"ERROR: Could not load config.py — {e}")
    sys.exit(1)

from modules.github_analyzer import (
    analyze_github_repo,
    cleanup_repository,
    InvalidGitHubURLError,
    RepositoryNotFoundError,
    CloneError,
)
from modules.repo_parser import parse_repository
from modules.code_analyzer import analyze_code
from modules.readme_analyzer import analyze_readme
from modules.repo_summarizer import summarize_repository
from modules.diagram_generator import generate_diagrams
from modules.paper_generator import PaperConfig, Author, generate_paper
from modules.reference_generator import generate_references
from modules.review_engine import review_and_improve
from modules.viva_generator import generate_viva_package
from exporters.pdf_exporter import build_pdf
from exporters.latex_exporter import build_latex


# ── helpers ───────────────────────────────────────────────────────────────────

SEPARATOR = "─" * 60


def _print_header():
    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║           AutoResearch AI  —  Paper Generator           ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print()


def _section(title: str):
    print()
    print(SEPARATOR)
    print(f"  {title}")
    print(SEPARATOR)


def _progress(section_name: str, current: int, total: int):
    bar_len = 30
    filled = int(bar_len * current / total)
    bar = "█" * filled + "░" * (bar_len - filled)
    print(f"  [{bar}] {current}/{total}  {section_name}", flush=True)


def _ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        value = input(f"  {prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        sys.exit(0)
    return value if value else default


def _ask_int(prompt: str, choices: list[int], default: int) -> int:
    choices_str = "/".join(str(c) for c in choices)
    while True:
        raw = _ask(f"{prompt} ({choices_str})", str(default))
        try:
            val = int(raw)
            if val in choices:
                return val
        except ValueError:
            pass
        print(f"    Please enter one of: {choices_str}")


def _ask_yes_no(prompt: str, default: bool = True) -> bool:
    suffix = "Y/n" if default else "y/N"
    raw = _ask(f"{prompt} ({suffix})", "y" if default else "n").lower()
    return raw in ("y", "yes", "")


def _collect_authors() -> list[Author]:
    authors = []
    print()
    print("  Enter author details (press Enter to skip optional fields).")
    num = _ask("Number of authors", "1")
    try:
        num = max(1, int(num))
    except ValueError:
        num = 1

    for i in range(num):
        print(f"\n  Author {i + 1}:")
        name = _ask("  Full name", f"Author {i + 1}")
        dept = _ask("  Department (optional)", "")
        inst = _ask("  Institution (optional)", "")
        email = _ask("  Email (optional)", "")
        authors.append(Author(name=name, department=dept, institution=inst, email=email))
    return authors


def _check_providers():
    configured = config.configured_providers()
    if not configured:
        print()
        print("  ⚠  WARNING: No LLM API keys are configured.")
        print("     Copy .env.example → .env and fill in at least one key.")
        print("     All LLM-dependent steps will fail until you do this.")
        print()
        if not _ask_yes_no("  Continue anyway (analysis-only mode)?", default=False):
            sys.exit(0)
    else:
        print(f"  ✓  Configured providers: {', '.join(configured)}")


# ── argument parsing ──────────────────────────────────────────────────────────

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AutoResearch AI — generate an academic paper from a GitHub repo.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              python main.py
              python main.py --url https://github.com/pallets/flask
              python main.py --url https://github.com/owner/repo --journal Springer --pages 10
              python main.py --url https://github.com/owner/repo --journal IEEE --pages 6 --no-review --viva
        """),
    )
    parser.add_argument("--url", help="GitHub repository URL (prompted if omitted)")
    parser.add_argument("--journal", choices=config.SUPPORTED_JOURNALS, help="Target journal style")
    parser.add_argument("--pages", type=int, choices=config.SUPPORTED_PAGE_LENGTHS, help="Target page length")
    parser.add_argument("--layout", choices=["single", "double"], default="double", help="Column layout for PDF (default: double)")
    parser.add_argument("--figures", type=int, choices=[1, 2, 3, 4], default=2, help="Number of diagrams to generate (default: 2)")
    parser.add_argument("--no-review", action="store_true", help="Skip the review & improvement pass")
    parser.add_argument("--viva", action="store_true", help="Generate viva questions + pitch + presentation script")
    parser.add_argument("--branch", help="Specific git branch to clone (default: repo default branch)")
    parser.add_argument("--output-dir", help="Directory for output files (default: ./outputs)")
    return parser.parse_args()


# ── main pipeline ─────────────────────────────────────────────────────────────

def main():
    _print_header()
    args = _parse_args()

    # ── override output dir if specified ─────────────────────────────────────
    if args.output_dir:
        output_dir = Path(args.output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
    else:
        output_dir = config.OUTPUT_DIR

    # ── provider check ────────────────────────────────────────────────────────
    _section("Step 0 — Provider Check")
    _check_providers()

    # ── repo URL ──────────────────────────────────────────────────────────────
    _section("Step 1 — Repository URL")
    url = args.url or _ask("GitHub repository URL")
    if not url:
        print("  No URL provided. Exiting.")
        sys.exit(1)

    # ── paper config ──────────────────────────────────────────────────────────
    _section("Step 2 — Paper Configuration")
    journal = args.journal or _ask("Journal style (IEEE/Springer/Elsevier/ACM)", "IEEE").upper()
    if journal not in config.SUPPORTED_JOURNALS:
        print(f"  Unknown journal '{journal}'. Defaulting to IEEE.")
        journal = "IEEE"

    pages = args.pages or _ask_int("Target page length", config.SUPPORTED_PAGE_LENGTHS, default=6)
    layout = args.layout
    num_figures = args.figures

    do_review = not args.no_review
    do_viva = args.viva or _ask_yes_no("Generate viva questions + pitch?", default=False)
    user_results = ""
    if _ask_yes_no("Do you have real output/results to include in Results section?", default=False):
        print("  Paste your results below. Enter a blank line when done.")
        lines = []
        while True:
            try:
                line = input()
            except (EOFError, KeyboardInterrupt):
                break
            if line == "":
                break
            lines.append(line)
        user_results = "\n".join(lines)

    authors = _collect_authors()

    paper_config = PaperConfig(
        journal=journal,
        page_length=pages,
        authors=authors,
        include_viva=do_viva,
        layout=layout,
        num_figures=num_figures,
        user_provided_results=user_results,
    )

    print()
    print(f"  Journal:   {journal}")
    print(f"  Pages:     {pages}")
    print(f"  Layout:    {layout} column")
    print(f"  Figures:   {num_figures}")
    print(f"  Review:    {'yes' if do_review else 'no'}")
    print(f"  Viva:      {'yes' if do_viva else 'no'}")
    print(f"  Authors:   {', '.join(a.name for a in authors)}")

    # ── clone + analyse ───────────────────────────────────────────────────────
    _section("Step 3 — Cloning & Analysing Repository")
    print(f"  Cloning: {url}")
    t0 = time.time()

    try:
        github_result = analyze_github_repo(url, branch=args.branch)
    except InvalidGitHubURLError as e:
        print(f"\n  ✗ Invalid URL: {e}")
        sys.exit(1)
    except RepositoryNotFoundError as e:
        print(f"\n  ✗ Repository not found: {e}")
        sys.exit(1)
    except CloneError as e:
        print(f"\n  ✗ Clone failed: {e}")
        sys.exit(1)

    metadata = github_result.metadata
    local_path = github_result.local_path
    print(f"  ✓ Cloned {metadata.full_name} in {time.time() - t0:.1f}s")
    print(f"    ★ {metadata.stars}  |  {metadata.primary_language}  |  {metadata.description or 'no description'}")

    try:
        parsed_repo = parse_repository(local_path)
        code_analysis = analyze_code(parsed_repo)
        readme_analysis = analyze_readme(local_path)

        print(f"  ✓ Parsed repo — {parsed_repo.total_files} files, "
              f"{code_analysis.total_lines_of_code} lines of code")
        print(f"    Architecture: {code_analysis.architecture_pattern}")
        if code_analysis.frameworks:
            fw = ", ".join(f.name for f in code_analysis.frameworks[:5])
            print(f"    Frameworks:   {fw}")

        print()
        print("  Running LLM repo summary (repo_analysis task)...")
        repo_summary = summarize_repository(metadata, code_analysis, readme_analysis)
        if repo_summary.generation_failed:
            print(f"  ⚠  LLM summary skipped: {repo_summary.failure_reason}")
        else:
            print(f"  ✓ Summary via {repo_summary.provider_used}")
            wrapped = textwrap.fill(repo_summary.summary_text, width=56, initial_indent="    ", subsequent_indent="    ")
            print(wrapped)

    except Exception as e:
        cleanup_repository(local_path)
        print(f"\n  ✗ Analysis failed: {e}")
        sys.exit(1)

    # ── diagrams ──────────────────────────────────────────────────────────────
    _section("Step 4 — Generating Diagrams")
    print(f"  Generating {num_figures} diagram(s)...")
    diagram_result = generate_diagrams(
        code_analysis,
        repo_summary=repo_summary if not repo_summary.generation_failed else None,
        num_figures=num_figures,
        output_dir=output_dir,
    )
    print(f"  ✓ Engine: {diagram_result.engine_used}  |  Labels: {diagram_result.labels_source}")
    for fig in diagram_result.figures:
        print(f"    • {fig.path.name}")
    for warn in diagram_result.warnings:
        print(f"  ⚠  {warn}")

    # ── paper generation ──────────────────────────────────────────────────────
    _section("Step 5 — Generating Paper Sections")
    print(f"  Targeting ~{pages} pages, {journal} style.\n")

    draft = generate_paper(
        metadata=metadata,
        code_analysis=code_analysis,
        readme_analysis=readme_analysis,
        paper_config=paper_config,
        repo_summary=repo_summary if not repo_summary.generation_failed else None,
        progress_callback=_progress,
    )
    print()
    failed = [s for s in draft.generation_log if s.startswith("FAILED")]
    if failed:
        print(f"  ⚠  {len(failed)} section(s) failed generation:")
        for f in failed:
            print(f"     {f}")
    else:
        print(f"  ✓ All {len(draft.sections)} sections generated  "
              f"(~{sum(len(t.split()) for t in draft.sections.values())} words total)")

    # ── review pass ───────────────────────────────────────────────────────────
    if do_review:
        _section("Step 6 — Review & Improvement Pass")
        print("  Scoring each section and rewriting weak ones...\n")
        review_report = review_and_improve(
            draft=draft,
            metadata=metadata,
            code_analysis=code_analysis,
            readme_analysis=readme_analysis,
            repo_summary=repo_summary if not repo_summary.generation_failed else None,
            progress_callback=_progress,
        )
        print()
        print(f"  ✓ Average score: {review_report.average_score:.1f}/10")
        if review_report.weak_sections:
            print(f"    Regenerated: {', '.join(review_report.weak_sections)}")
        for r in review_report.reviews:
            flag = "↑" if r.was_regenerated else " "
            print(f"    {flag} [{r.score:2d}/10]  {r.section_name}")
    else:
        print()
        print("  Review pass skipped (--no-review).")

    # ── references ────────────────────────────────────────────────────────────
    _section("Step 7 — Generating References")
    print("  Generating reference list...")
    try:
        references = generate_references(metadata, code_analysis, journal, pages)
        print(f"  ✓ {len(references.entries)} references generated")
    except Exception as e:
        from modules.reference_generator import ReferenceList
        references = ReferenceList(entries=[])
        print(f"  ⚠  Reference generation failed: {e}")

    # ── viva package ──────────────────────────────────────────────────────────
    viva_package = None
    if do_viva:
        _section("Step 8 — Generating Viva Package")
        print("  Generating questions, elevator pitch, and presentation script...")
        try:
            viva_package = generate_viva_package(
                metadata=metadata,
                code_analysis=code_analysis,
                readme_analysis=readme_analysis,
                repo_summary=repo_summary if not repo_summary.generation_failed else None,
            )
            print(f"  ✓ {len(viva_package.questions)} viva questions generated")
            print(f"    Elevator pitch: {len(viva_package.elevator_pitch.split())} words")
            print(f"    Presentation script: {len(viva_package.presentation_script.split())} words")
        except Exception as e:
            print(f"  ⚠  Viva generation failed: {e}")

    # ── export ────────────────────────────────────────────────────────────────
    _section("Step 9 — Exporting Outputs")

    safe_name = metadata.repo.replace(" ", "_")
    pdf_path = output_dir / f"{safe_name}_{journal}.pdf"
    tex_path = output_dir / f"{safe_name}_{journal}.tex"

    try:
        built_pdf = build_pdf(
            draft=draft,
            references=references,
            diagrams=diagram_result,
            output_path=pdf_path,
            viva_package=viva_package,
        )
        print(f"  ✓ PDF  →  {built_pdf}")
    except Exception as e:
        print(f"  ✗ PDF export failed: {e}")

    try:
        built_tex = build_latex(
            draft=draft,
            references=references,
            diagrams=diagram_result,
            output_path=tex_path,
            viva_package=viva_package,
        )
        print(f"  ✓ LaTeX →  {built_tex}")
    except Exception as e:
        print(f"  ✗ LaTeX export failed: {e}")

    # ── cleanup ───────────────────────────────────────────────────────────────
    cleanup_repository(local_path)

    # ── done ──────────────────────────────────────────────────────────────────
    _section("Done")
    print(f"  Paper title : {draft.title}")
    print(f"  Output dir  : {output_dir}")
    print()
    print("  Files generated:")
    for f in output_dir.iterdir():
        print(f"    • {f.name}")
    print()


if __name__ == "__main__":
    main()
