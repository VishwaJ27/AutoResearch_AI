"""
api.py

FastAPI backend for AutoResearch AI.

Exposes the existing CLI pipeline as a set of REST endpoints that the
React dashboard calls. Every piece of paper-generation logic lives in
the existing modules/ and exporters/ packages — this file is purely a
thin HTTP adapter on top of them.

Endpoints
---------
GET  /api/health                    liveness check
GET  /api/system/status             provider connectivity + job stats
POST /api/analyze                   clone + analyse a repo (sync, ~5-30s)
POST /api/jobs                      start a full paper-generation job (async)
GET  /api/jobs                      list all jobs (newest first)
GET  /api/jobs/{job_id}             poll a single job's status + progress
DELETE /api/jobs/{job_id}           remove a job record
GET  /api/jobs/{job_id}/download/{fmt}  stream a generated file (pdf | tex)
GET  /api/config/options            all static config choices (journals, pages…)

Running
-------
    uvicorn api:app --reload --port 8000
"""

from __future__ import annotations

import os
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Optional

import config
from jobs import store, Job, JobStatus

# ── FastAPI + helpers ─────────────────────────────────────────────────────────
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
import re

app = FastAPI(
    title="AutoResearch AI",
    description="Convert any GitHub repository into a structured research paper.",
    version="1.0.0",
)

# Allow the Vite dev server (port 5173) and any same-origin requests.
# In production the React build is served as static files from the same
# origin, so CORS is only needed during local development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:4173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request / Response models ─────────────────────────────────────────────────

GITHUB_URL_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$"
)


class AnalyzeRequest(BaseModel):
    url: str = Field(..., description="GitHub repository URL")
    branch: Optional[str] = Field(None, description="Branch to clone (default: repo default)")

    @field_validator("url")
    @classmethod
    def validate_github_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not GITHUB_URL_RE.match(v):
            raise ValueError(
                "Must be a valid GitHub repository URL "
                "(e.g. https://github.com/owner/repo)"
            )
        return v


class AuthorInput(BaseModel):
    name: str = Field("Author Name", min_length=1)
    department: str = ""
    institution: str = ""
    email: str = ""


class GenerateRequest(BaseModel):
    url: str
    branch: Optional[str] = None
    journal: str = Field("IEEE", description="IEEE | Springer | Elsevier | ACM")
    page_length: int = Field(6, description="4 | 6 | 8 | 10 | 12 | 15")
    layout: str = Field("double", description="single | double")
    num_figures: int = Field(2, ge=1, le=4)
    include_viva: bool = False
    run_review: bool = True
    authors: list[AuthorInput] = Field(
        default_factory=lambda: [AuthorInput(name="Author Name")]
    )
    user_provided_results: str = ""

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        return v.strip().rstrip("/")

    @field_validator("journal")
    @classmethod
    def validate_journal(cls, v: str) -> str:
        if v not in config.SUPPORTED_JOURNALS:
            raise ValueError(f"journal must be one of {config.SUPPORTED_JOURNALS}")
        return v

    @field_validator("page_length")
    @classmethod
    def validate_pages(cls, v: int) -> int:
        if v not in config.SUPPORTED_PAGE_LENGTHS:
            raise ValueError(f"page_length must be one of {config.SUPPORTED_PAGE_LENGTHS}")
        return v

    @field_validator("layout")
    @classmethod
    def validate_layout(cls, v: str) -> str:
        if v not in ("single", "double"):
            raise ValueError("layout must be 'single' or 'double'")
        return v


# ── Helpers ───────────────────────────────────────────────────────────────────

def _safe_str(v: Any) -> Optional[str]:
    return str(v) if v is not None else None


def _metadata_to_dict(metadata) -> dict:
    """Serialise RepoMetadata to a JSON-safe dict."""
    return {
        "full_name": metadata.full_name,
        "owner": metadata.owner,
        "repo": metadata.repo,
        "description": metadata.description,
        "stars": metadata.stars,
        "forks": metadata.forks,
        "open_issues": metadata.open_issues,
        "primary_language": metadata.primary_language,
        "topics": metadata.topics,
        "license_name": metadata.license_name,
        "default_branch": metadata.default_branch,
        "is_fork": metadata.is_fork,
        "created_at": metadata.created_at,
        "updated_at": metadata.updated_at,
        "html_url": metadata.html_url,
        "size_kb": metadata.size_kb,
    }


def _code_analysis_to_dict(code_analysis) -> dict:
    """Serialise CodeAnalysis to a JSON-safe dict."""
    return {
        "architecture_pattern": code_analysis.architecture_pattern,
        "frameworks": [
            {"name": f.name, "category": f.category, "ecosystem": f.ecosystem}
            for f in code_analysis.frameworks
        ],
        "api_routes": [
            {"method": r.method, "path": r.path, "framework": r.framework}
            for r in code_analysis.api_routes[:20]
        ],
        "algorithm_signals": code_analysis.algorithm_signals,
        "entry_points": code_analysis.entry_points,
        "total_lines_of_code": code_analysis.total_lines_of_code,
        "lines_per_language": code_analysis.lines_per_language,
    }


def _readme_to_dict(readme) -> dict:
    return {
        "has_readme": readme.has_readme,
        "title": readme.title,
        "description": readme.description,
        "features": readme.features[:10],
        "word_count": readme.word_count,
    }


# ── Background worker ─────────────────────────────────────────────────────────

def _run_pipeline(job: Job, req: GenerateRequest) -> None:
    """
    Runs the full paper generation pipeline in a background thread.
    Updates job.status, job.progress, and job.events throughout.
    Never raises — all exceptions are caught and recorded in job.error.
    """
    from modules.github_analyzer import (
        analyze_github_repo, cleanup_repository,
        InvalidGitHubURLError, RepositoryNotFoundError, CloneError,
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

    local_path = None
    job.started_at = time.time()

    try:
        # ── Step 1: Clone + analyse ──────────────────────────────────────────
        job.status = JobStatus.ANALYZING
        job.progress = 5
        job.log(f"Cloning repository: {req.url}", step="Cloning")

        try:
            github_result = analyze_github_repo(req.url, branch=req.branch)
        except InvalidGitHubURLError as e:
            raise ValueError(f"Invalid GitHub URL: {e}") from e
        except RepositoryNotFoundError as e:
            raise ValueError(f"Repository not found or inaccessible: {e}") from e
        except CloneError as e:
            raise ValueError(f"Failed to clone repository: {e}") from e

        local_path = github_result.local_path
        metadata = github_result.metadata
        job.log(
            f"Cloned {metadata.full_name} "
            f"({metadata.primary_language}, ★{metadata.stars})",
            step="Cloning",
        )
        job.progress = 15

        # Heuristic analysis (fast, no LLM)
        job.log("Parsing repository files…", step="Parsing")
        parsed_repo = parse_repository(local_path)
        code_analysis = analyze_code(parsed_repo)
        readme_analysis = analyze_readme(local_path)
        job.log(
            f"Parsed {parsed_repo.total_files} files, "
            f"{code_analysis.total_lines_of_code} lines of code. "
            f"Architecture: {code_analysis.architecture_pattern}",
            step="Parsing",
        )
        job.progress = 25

        # LLM repo summary
        job.log("Generating repository summary (LLM)…", step="Summarising")
        repo_summary = summarize_repository(metadata, code_analysis, readme_analysis)
        if repo_summary.generation_failed:
            job.log(
                f"LLM summary skipped (will continue without it): "
                f"{repo_summary.failure_reason}",
                step="Summarising",
            )
            repo_summary_arg = None
        else:
            job.log(
                f"Summary generated via {repo_summary.provider_used}.",
                step="Summarising",
            )
            repo_summary_arg = repo_summary

        # Store repo info for the UI
        job.repo_info = {
            "metadata": _metadata_to_dict(metadata),
            "languages": github_result.languages,
            "code_analysis": _code_analysis_to_dict(code_analysis),
            "readme": _readme_to_dict(readme_analysis),
            "llm_summary": repo_summary.summary_text if not repo_summary.generation_failed else "",
            "total_files": parsed_repo.total_files,
            "truncated": parsed_repo.truncated,
        }
        job.progress = 30

        # ── Step 2: Diagrams ─────────────────────────────────────────────────
        job.log(f"Generating {req.num_figures} diagram(s)…", step="Diagrams")

        output_dir = config.OUTPUT_DIR / job.job_id
        output_dir.mkdir(parents=True, exist_ok=True)

        diagram_result = generate_diagrams(
            code_analysis,
            repo_summary=repo_summary_arg,
            num_figures=req.num_figures,
            output_dir=output_dir,
        )
        job.diagram_paths = [str(f.path) for f in diagram_result.figures if f.path.exists()]
        job.log(
            f"Diagrams: engine={diagram_result.engine_used}, "
            f"labels={diagram_result.labels_source}, "
            f"count={len(diagram_result.figures)}",
            step="Diagrams",
        )
        if diagram_result.warnings:
            for w in diagram_result.warnings:
                job.log(f"⚠ {w}", step="Diagrams")
        job.progress = 40

        # ── Step 3: Paper generation ─────────────────────────────────────────
        job.status = JobStatus.GENERATING
        job.log(
            f"Starting paper generation — {req.journal}, {req.page_length} pages…",
            step="Generating",
        )

        authors = [
            Author(
                name=a.name,
                department=a.department,
                institution=a.institution,
                email=a.email,
            )
            for a in req.authors
        ]

        paper_config = PaperConfig(
            journal=req.journal,
            page_length=req.page_length,
            authors=authors,
            include_viva=req.include_viva,
            layout=req.layout,
            num_figures=req.num_figures,
            user_provided_results=req.user_provided_results,
        )

        # Map generation progress (steps 0–N) to progress range 40–70
        _gen_progress_base = 40
        _gen_progress_range = 30

        def _gen_progress_cb(section_name: str, current: int, total: int) -> None:
            pct = _gen_progress_base + int(_gen_progress_range * current / total)
            job.progress = pct
            job.log(
                f"Writing section {current}/{total}: {section_name}",
                step=section_name,
                current=current,
                total=total,
            )

        draft = generate_paper(
            metadata=metadata,
            code_analysis=code_analysis,
            readme_analysis=readme_analysis,
            paper_config=paper_config,
            repo_summary=repo_summary_arg,
            progress_callback=_gen_progress_cb,
        )

        failed_sections = [s for s in draft.generation_log if s.startswith("FAILED")]
        if failed_sections:
            for f in failed_sections:
                job.log(f"⚠ {f}", step="Generating")
        job.log(
            f"Paper draft complete: {len(draft.sections)} sections, "
            f"~{sum(len(t.split()) for t in draft.sections.values())} words",
            step="Generating",
        )
        job.progress = 70

        # ── Step 4: Review pass ───────────────────────────────────────────────
        if req.run_review:
            job.status = JobStatus.REVIEWING
            job.log("Starting review and improvement pass…", step="Reviewing")

            _rev_progress_base = 70
            _rev_progress_range = 15

            def _rev_progress_cb(section_name: str, current: int, total: int) -> None:
                pct = _rev_progress_base + int(_rev_progress_range * current / total)
                job.progress = pct
                job.log(
                    f"Reviewing section {current}/{total}: {section_name}",
                    step=f"Review: {section_name}",
                    current=current,
                    total=total,
                )

            review_report = review_and_improve(
                draft=draft,
                metadata=metadata,
                code_analysis=code_analysis,
                readme_analysis=readme_analysis,
                repo_summary=repo_summary_arg,
                progress_callback=_rev_progress_cb,
            )
            job.log(
                f"Review complete: avg score {review_report.average_score:.1f}/10, "
                f"regenerated: {len(review_report.weak_sections)} section(s)",
                step="Reviewing",
            )
        job.progress = 85

        # ── Step 5: References ────────────────────────────────────────────────
        job.log("Generating references…", step="References")
        try:
            references = generate_references(
                metadata, code_analysis, req.journal, req.page_length
            )
            job.log(f"Generated {len(references.entries)} references.", step="References")
        except Exception as e:
            from modules.reference_generator import ReferenceList
            references = ReferenceList(entries=[])
            job.log(f"⚠ Reference generation failed: {e}", step="References")
        job.progress = 88

        # ── Step 6: Viva package (optional) ───────────────────────────────────
        viva_package = None
        if req.include_viva:
            job.log("Generating viva package…", step="Viva")
            try:
                viva_package = generate_viva_package(
                    metadata=metadata,
                    code_analysis=code_analysis,
                    readme_analysis=readme_analysis,
                    repo_summary=repo_summary_arg,
                )
                job.log(
                    f"Viva package: {len(viva_package.questions)} questions generated.",
                    step="Viva",
                )
            except Exception as e:
                job.log(f"⚠ Viva generation failed: {e}", step="Viva")
        job.progress = 90

        # ── Step 7: Export ────────────────────────────────────────────────────
        job.status = JobStatus.EXPORTING
        safe_name = metadata.repo.replace(" ", "_")
        pdf_path = output_dir / f"{safe_name}_{req.journal}.pdf"
        tex_path = output_dir / f"{safe_name}_{req.journal}.tex"

        job.log("Exporting PDF…", step="Exporting PDF")
        try:
            build_pdf(
                draft=draft,
                references=references,
                diagrams=diagram_result,
                output_path=pdf_path,
                viva_package=viva_package,
            )
            job.pdf_path = str(pdf_path)
            job.log(f"PDF exported: {pdf_path.name}", step="Exporting PDF")
        except Exception as e:
            job.log(f"⚠ PDF export failed: {e}", step="Exporting PDF")
        job.progress = 95

        job.log("Exporting LaTeX…", step="Exporting LaTeX")
        try:
            build_latex(
                draft=draft,
                references=references,
                diagrams=diagram_result,
                output_path=tex_path,
                viva_package=viva_package,
            )
            job.tex_path = str(tex_path)
            job.log(f"LaTeX exported: {tex_path.name}", step="Exporting LaTeX")
        except Exception as e:
            job.log(f"⚠ LaTeX export failed: {e}", step="Exporting LaTeX")

        job.progress = 100
        job.status = JobStatus.DONE
        job.finished_at = time.time()
        job.log(
            f"✓ Generation complete in "
            f"{job.finished_at - job.started_at:.1f}s",
            step="Done",
        )

    except Exception as exc:
        job.status = JobStatus.FAILED
        job.error = str(exc)
        job.finished_at = time.time()
        job.log(f"✗ Pipeline failed: {exc}", step="Failed")
        # Log full traceback for server-side debugging only
        traceback.print_exc()

    finally:
        # Always clean up the temp clone
        if local_path is not None:
            try:
                from modules.github_analyzer import cleanup_repository
                cleanup_repository(local_path)
            except Exception:
                pass


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok", "timestamp": time.time()}


@app.get("/api/config/options")
def config_options():
    """Return all static configuration choices for populating UI dropdowns."""
    return {
        "journals": config.SUPPORTED_JOURNALS,
        "page_lengths": config.SUPPORTED_PAGE_LENGTHS,
        "layouts": ["single", "double"],
        "figure_counts": [1, 2, 3, 4],
        "task_providers": config.TASK_DEFAULT_PROVIDER,
        "fallback_providers": config.FALLBACK_PROVIDERS,
    }


@app.get("/api/system/status")
def system_status():
    """
    Returns provider connectivity status and job statistics.
    Does NOT make live LLM calls — just reports which providers have keys
    configured, which is cheap and instant.
    """
    providers = []
    for name, cfg in config.PROVIDER_CONFIGS.items():
        has_key = bool(cfg.get("api_key"))
        is_primary = name in config.TASK_DEFAULT_PROVIDER.values()
        is_fallback = name in config.FALLBACK_PROVIDERS
        role = "primary" if is_primary else ("fallback" if is_fallback else "unused")
        providers.append({
            "name": name,
            "configured": has_key,
            "model": cfg.get("model", ""),
            "role": role,
            "tasks": [
                task for task, provider in config.TASK_DEFAULT_PROVIDER.items()
                if provider == name
            ],
        })

    return {
        "providers": providers,
        "configured_count": len(config.configured_providers()),
        "llm_provider_mode": config.LLM_PROVIDER,
        "job_stats": store.stats(),
        "output_dir": str(config.OUTPUT_DIR),
        "github_token_set": bool(config.GITHUB_TOKEN),
    }


@app.post("/api/analyze")
def analyze_repo(req: AnalyzeRequest):
    """
    Synchronously clones and analyses a repository.
    Returns structured metadata + code analysis so the UI can display
    repo information before the user commits to generating a full paper.
    Typical time: 5–30 s depending on repo size and clone speed.
    """
    from modules.github_analyzer import (
        analyze_github_repo, cleanup_repository,
        InvalidGitHubURLError, RepositoryNotFoundError, CloneError,
    )
    from modules.repo_parser import parse_repository
    from modules.code_analyzer import analyze_code
    from modules.readme_analyzer import analyze_readme

    local_path = None
    try:
        try:
            result = analyze_github_repo(req.url, branch=req.branch)
        except InvalidGitHubURLError as e:
            raise HTTPException(status_code=422, detail=str(e))
        except RepositoryNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except CloneError as e:
            raise HTTPException(status_code=502, detail=str(e))

        local_path = result.local_path
        parsed = parse_repository(local_path)
        code = analyze_code(parsed)
        readme = analyze_readme(local_path)

        return {
            "metadata": _metadata_to_dict(result.metadata),
            "languages": result.languages,
            "code_analysis": _code_analysis_to_dict(code),
            "readme": _readme_to_dict(readme),
            "total_files": parsed.total_files,
            "truncated": parsed.truncated,
        }
    finally:
        if local_path is not None:
            try:
                from modules.github_analyzer import cleanup_repository
                cleanup_repository(local_path)
            except Exception:
                pass


@app.post("/api/jobs", status_code=202)
def create_job(req: GenerateRequest, background_tasks: BackgroundTasks):
    """
    Start an async paper generation job. Returns immediately with a job_id.
    Poll GET /api/jobs/{job_id} to track progress.
    """
    if not config.configured_providers():
        raise HTTPException(
            status_code=503,
            detail=(
                "No LLM provider API keys are configured. "
                "Add at least one key to your .env file and restart the server."
            ),
        )

    job = store.create(
        repo_url=req.url,
        journal=req.journal,
        page_length=req.page_length,
    )
    background_tasks.add_task(_run_pipeline, job, req)
    return {"job_id": job.job_id, "status": job.status.value}


@app.get("/api/jobs")
def list_jobs():
    """List all jobs, newest first."""
    return {"jobs": [j.to_dict() for j in store.all()]}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    """Poll a job's current status and progress."""
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return job.to_dict()


@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: str):
    """Remove a job record (does not cancel a running job)."""
    if not store.delete(job_id):
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")


@app.get("/api/jobs/{job_id}/download/{fmt}")
def download_file(job_id: str, fmt: str):
    """
    Stream a generated file to the browser.
    fmt: 'pdf' | 'tex'
    """
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status != JobStatus.DONE:
        raise HTTPException(status_code=409, detail="Job has not completed yet.")

    fmt = fmt.lower()
    if fmt == "pdf":
        path = job.pdf_path
        media_type = "application/pdf"
    elif fmt == "tex":
        path = job.tex_path
        media_type = "application/x-tex"
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format '{fmt}'. Use 'pdf' or 'tex'."
        )

    if not path or not Path(path).exists():
        raise HTTPException(
            status_code=404,
            detail=f"The {fmt.upper()} file was not generated for this job. "
                   "Check job events for details."
        )

    return FileResponse(
        path=path,
        media_type=media_type,
        filename=Path(path).name,
    )


# ── Serve React build in production ──────────────────────────────────────────
# When `npm run build` has been run, serve the compiled frontend from
# frontend/dist. The API routes above take precedence because they are
# registered first.

_frontend_dist = Path(__file__).parent / "frontend" / "dist"
if _frontend_dist.exists():
    class SPAStaticFiles(StaticFiles):
        """Serve index.html for client-side routes (e.g. /papers, /new) so a
        browser refresh doesn't 404 and API typos still return JSON 404s."""
        async def get_response(self, path, scope):
            try:
                return await super().get_response(path, scope)
            except Exception as exc:  # starlette HTTPException 404
                if getattr(exc, "status_code", None) == 404 and not path.startswith("api/"):
                    return await super().get_response("index.html", scope)
                raise

    app.mount("/", SPAStaticFiles(directory=str(_frontend_dist), html=True), name="frontend")